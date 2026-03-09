# GitSync - Automated GitHub Synchronization

GitSync is a Python-based tool that uses GitHub webhooks to automatically keep local repositories up to date. It is particularly useful for server environments (e.g., FiveM) where code changes on GitHub should be immediately transferred to the server.

## Features
- **Automatic Update:** Synchronizes repositories on every push to GitHub. Can be disabled in `config.json`.
- **Version Awareness:** Checks `version.txt` during auto-updates to log version changes.
- **Configurable Port:** Easily change the listening port in the configuration.
- **Submodule Support:** Automatically updates Git submodules as well.
- **Discord Integration:** Sends notifications about successful updates to a Discord webhook.
- **Permission Management:** Sets file permissions (default: user `bbrp`) after synchronization.
- **Auto-Stash & Rebase:** Safely handles local changes in the repository.
- **Automatic Git Setup:** Configures Git user (`FloBa Media`) automatically at startup.

## Prerequisites
Ensure that Python 3 and the required packages are installed:

```bash
# Install system packages (Debian/Ubuntu)
sudo apt update
sudo apt install python3 python3-pip git screen sudo

# Install Python dependencies
pip3 install Flask requests
```

## Installation & Setup

1. **Clone Repository:**
   ```bash
   git clone https://github.com/Ovara-Service/GitSync.git /opt/githubsync
   cd /opt/githubsync
   ```

2. **Configuration (`config.json`):**
   Create a `config.json` in the `config/` directory (based on `config.json.example`).
   ```json
   {
       "PORT": 5000,
       "AUTO_UPDATE": true,
       "DEFAULT_USER": "bbrp",
       "REPOS": [
           {
               "repo_name": "your-repo-name",
               "branch": "main",
               "path": "/path/to/local/folder",
               "user": "bbrp",
               "PUSH_ON_LOCAL_CHANGES": true
           }
       ]
   }
   ```
   *Note: `PORT` defines the Flask port (default: 5000). `AUTO_UPDATE` enables/disables the `git pull` on startup. `DEFAULT_USER` is the default Linux user for Git operations if no specific `user` is specified in the repo object. `PUSH_ON_LOCAL_CHANGES` (optional, default: true) determines whether local changes should be automatically committed and pushed (true) or if the update should be aborted with an error message (false).*

3. **Secrets (`secrets.json`):**
   Create a `secrets.json` in the `config/` directory (based on `secrets.json.example`).
   ```json
   {
       "GITHUB_SECRET": "YourWebhookSecret",
       "GITHUB_PAT": "YourGitHubPersonalAccessToken",
       "DISCORD_WEBHOOK": "https://discord.com/api/webhooks/..."
   }
   ```
   *Note: The `GITHUB_PAT` is required to clone private repositories.*

4. **Setup GitHub Webhook:**
   - Go to your GitHub repository -> `Settings` -> `Webhooks` -> `Add webhook`.
   - **Payload URL:** `http://your-server-ip:5000/webhook` (or your configured port)
   - **Content type:** `application/json`
   - **Secret:** The `GITHUB_SECRET` defined in `secrets.json`.
   - **Events:** `Just the push event.`

## Starting the Service

### Start Manually
```bash
python3 app.py
```

### With Screen (Background)
You can use the provided scripts:
- `start.sh`: Starts the app in a new screen session named `githubsync`.
- `checkstart.sh`: Restarts the session (useful for cronjobs).

**Tip:** You can set up `checkstart.sh` as a cronjob to ensure the service is always running:
```bash
crontab -e
# Add the following line (check every 5 minutes):
*/5 * * * * /opt/githubsync/checkstart.sh > /dev/null 2>&1
```

## Permissions & Security
The script executes Git commands using `sudo -u [user]`.
1. The user starting `app.py` (e.g., `root`) must be authorized to run `sudo` without a password for the target user (default: `bbrp`).
2. The script sets the file permissions of the target folder (`chown -R`) after each update.
3. Ensure that the `/opt/githubsync` directory and its subfolders are writable for the executing user.
