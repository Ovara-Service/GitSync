from flask import Flask, request
import os
import subprocess
import json
import hmac
import hashlib
import requests
import time
import logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(levelname)s - %(message)s')
# Adding file handler
file_handler = logging.FileHandler('app.log')
file_handler.setLevel(logging.INFO)
file_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
logging.getLogger('').addHandler(file_handler)

import sys

def load_config():
    # Determine the script's directory to find the config folder
    base_dir = os.path.dirname(os.path.abspath(__file__))
    config_path = os.path.join(base_dir, 'config', 'config.json')

    try:
        with open(config_path, 'r') as config_file:
            return json.load(config_file)
    except FileNotFoundError:
        logging.error(f'Configuration file {config_path} not found. Aborting.')
    except json.JSONDecodeError:
        logging.error(f'Error parsing configuration file {config_path}. Check the format. Aborting.')
    except PermissionError:
        logging.error(f'No permission to read configuration file {config_path}. Aborting.')
    except Exception as e:
        logging.error(f'An unexpected error occurred while loading config: {str(e)}. Aborting.')

    sys.exit(1)

CONFIG = load_config()

if CONFIG:
    default_user = CONFIG.get("DEFAULT_USER", "bbrp")
    subprocess.run(["sudo", "-u", default_user, "git", "config", "--global", "user.email", "admin@floba-media.de"])
    subprocess.run(["sudo", "-u", default_user, "git", "config", "--global", "user.name", "FloBa Media"])

app = Flask(__name__)

def load_version():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    version_path = os.path.join(base_dir, 'version.txt')
    try:
        with open(version_path, 'r') as f:
            return f.read().strip()
    except FileNotFoundError:
        return "Unknown"



# Determine the script's directory for secrets.json
base_dir = os.path.dirname(os.path.abspath(__file__))
secrets_path = os.path.join(base_dir, 'config', 'secrets.json')

def load_secrets(path):
    try:
        with open(path, 'r') as file:
            return json.load(file)
    except FileNotFoundError:
        logging.error(f'Secrets file {path} not found. Aborting.')
    except json.JSONDecodeError:
        logging.error(f'Error parsing secrets file {path}. Check the format. Aborting.')
    except Exception as e:
        logging.error(f'An unexpected error occurred while loading secrets: {str(e)}. Aborting.')
    
    sys.exit(1)

SECRETS = load_secrets(secrets_path)

GITHUB_SECRET = SECRETS["GITHUB_SECRET"]
GITHUB_PAT = SECRETS["GITHUB_PAT"]
DISCORD_WEBHOOK = SECRETS["DISCORD_WEBHOOK"]

@app.route('/webhook', methods=['POST'])
def handle_webhook():
    # Attempt to reload configuration; load_config will exit the script if it fails
    current_config = load_config() 
    
    # Check the signature header
    payload_body = request.data
    payload = request.get_json()

    if not verify_github_signature(payload_body):
        print("Signature verification failed!")
        return 'Unauthorized', 401

    # Debug message: Output repository name and branch
    if 'repository' in payload and 'name' in payload['repository'] and 'ref' in payload:
        print(f"Received request for repository: {payload['repository']['name']} and branch: {payload['ref']}")

        for repo_config in current_config["REPOS"]:
            if (payload['repository']['name'] == repo_config['repo_name'] and 
                payload['ref'] == f"refs/heads/{repo_config['branch']}"):
				
                repo_path = repo_config['path']
                repo_user = repo_config.get('user', current_config.get("DEFAULT_USER", "bbrp"))
                
                print(f"Repository and branch match the configuration. Updating {repo_path} with user {repo_user} ...")
                
                # Execute git clone or pull in the specified folder
                if os.path.exists(os.path.join(repo_path, ".git")):
                    # If a git repository exists, perform git pull
                    os.chdir(repo_path)
                    
                    # Check for local changes
                    status_result = subprocess.run(["sudo", "-u", repo_user, "git", "status", "--porcelain"], capture_output=True, text=True)
                    has_local_changes = bool(status_result.stdout.strip())
                    
                    push_local = repo_config.get("PUSH_ON_LOCAL_CHANGES", True)
                    
                    if has_local_changes and not push_local:
                        error_msg = f"Local changes detected in {repo_config['repo_name']} ({repo_config['branch']}) at {repo_path}, but PUSH_ON_LOCAL_CHANGES is set to false. Aborting update."
                        logging.error(error_msg)
                        send_discord_notification(
                            f"Update Aborted: {repo_config['repo_name']}", 
                            f"Local changes were detected, but automatic pushing is disabled.\nLocation: ```{repo_path}```", 
                            color=0xff0000
                        )
                        return 'Local changes detected, update aborted', 200

                    subprocess.run(["sudo", "-u", repo_user, "git", "add", "."])
                    subprocess.run(["sudo", "-u", repo_user, "git", "commit", "-m", "Local changes"])
                    subprocess.run(["sudo", "-u", repo_user, "git", "pull", "--rebase", "--autostash", "origin", repo_config['branch']])
                    subprocess.run(["sudo", "-u", repo_user, "git", "submodule", "update", "--init", "--recursive", "--remote"])
                    subprocess.run(["sudo", "-u", repo_user, "git", "push", "origin", repo_config['branch']])
                else:
                    # If no git repository exists, clone the repository
                    repo_name = payload['repository']['full_name']
					
                    repo_url = f"https://x-access-token:{GITHUB_PAT}@github.com/{repo_name}.git"
                    subprocess.run(["sudo", "-u", repo_user, "git", "clone", "-b", repo_config['branch'], "--recursive", repo_url, repo_path])
					
                # Set ownership to the configured user
                subprocess.run(["chown", "-R", f"{repo_user}:{repo_user}", repo_path])
                send_discord_notification(f"Updated {payload['repository']['name']} ({repo_config['branch']})", f"Github Sync updated a resource!\n ```{payload['repository']['name']}```\n Commit\n ```{payload['head_commit']['message']}```\n Location\n ```{repo_path}```")
                return 'OK', 200
        return 'No configuration found!', 200
    else:
        print("Repository or branch does not match the configuration.")
        return 'Not Interested', 200

def verify_github_signature(payload_body):
    # Get the header signature from GitHub
    signature = request.headers.get('X-Hub-Signature')
    if signature:
        # Create our signature using the POST content and the secret
        mac = hmac.new(bytes(GITHUB_SECRET, 'utf-8'), msg=payload_body, digestmod=hashlib.sha1)
        expected_signature = f"sha1={mac.hexdigest()}"
        return hmac.compare_digest(expected_signature, signature)
    return False
	
def send_discord_notification(title, message, color=0x00ff00):
    data = {
        "username": "Githubsync",
        "embeds": [
            {
                "title": title,
                "description": message,
                "color": color
            }
        ]
    }
    headers = {'Content-Type': 'application/json'}
    
    response = requests.post(DISCORD_WEBHOOK, data=json.dumps(data), headers=headers)
    return response.status_code

if __name__ == "__main__":
    # Auto-Update
    if CONFIG and CONFIG.get("AUTO_UPDATE", True):
        logging.info("Checking for updates...")
        try:
            old_version = load_version()
            subprocess.run(["git", "pull"], check=True)
            new_version = load_version()
            if old_version != new_version:
                logging.info(f"Updated from {old_version} to {new_version}.")
            else:
                logging.info("Already up to date.")
        except Exception as e:
            logging.error(f"Failed to auto-update: {e}")
    else:
        logging.info("Auto-update is disabled in config.")

    port = CONFIG.get("PORT", 5000) if CONFIG else 5000
    print(f"Flask app started and listening on port {port}...")
    app.run(host='0.0.0.0', port=port)