# Deploying to the homelab

A systemd timer runs `deploy.sh` every 15 minutes. It pulls the pipeline image,
keeps Prefect running, and smoke-tests any image that hasn't passed yet.

**Needs:** Linux amd64, Docker with Compose, git, and a `deployer` user in the
`docker` group.

## One-time install

```bash
# 1. Create the folder, owned by deployer
cd /srv
sudo install -d -o deployer -g deployer /srv/nyc-tlc-pipeline

# 2. Clone repo as deployer. Use the https URL; the repo is public
sudo -u deployer git clone https://github.com/KevinSeek/nyc-tlc-pipeline.git /srv/nyc-tlc-pipeline

# 3. Create .env with the env variable. Pass in this way due to access permission
echo "IMAGE_TAG=main" | sudo -u deployer tee /srv/nyc-tlc-pipeline/deploy/.env

# 4. Copy both unit files to systemd's folder
sudo cp /srv/nyc-tlc-pipeline/deploy/nyc-tlc-deploy.service /srv/nyc-tlc-pipeline/deploy/nyc-tlc-deploy.timer /etc/systemd/system/

# 5. Make systemd read them, then check them (no output = no problems)
sudo systemctl daemon-reload
systemd-analyze verify /etc/systemd/system/nyc-tlc-deploy.*

# 6. Run once by hand and read the log
sudo systemctl start nyc-tlc-deploy.service
sudo journalctl -u nyc-tlc-deploy.service -n 50 --no-pager

# 7. Turn on the schedule.
sudo systemctl enable --now nyc-tlc-deploy.timer
```

## Check it's working

```bash
systemctl list-timers 'nyc-tlc*'
systemctl status nyc-tlc-deploy.service
```

Prefect listens only on the server's own localhost. To open the UI, run this on your machine,
then go to http://localhost:4200:

```bash
ssh -L 4200:127.0.0.1:4200 <server>
```

## Updating these files

The timer updates the **image only**, not the files in this folder.

```bash
# Get the latest repo files, as deployer
## Make git stop if someone edited files on the server, instead of creating a merge there.
sudo -u deployer git -C /srv/nyc-tlc-pipeline pull --ff-only

# Only if a unit file changed.
sudo cp /srv/nyc-tlc-pipeline/deploy/nyc-tlc-deploy.service /srv/nyc-tlc-pipeline/deploy/nyc-tlc-deploy.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl restart nyc-tlc-deploy.timer
```

## Rollback

In `deploy/.env`, set `IMAGE_TAG` to the full commit SHA of a good build. The
next run pulls and smoke-tests it. Set it back to `main` to follow new builds again.

## Stopping

```bash
sudo systemctl disable --now nyc-tlc-deploy.timer
cd /srv/nyc-tlc-pipeline/deploy
sudo -u deployer docker compose down
```

**Never use `down -v`.** It deletes both data volumes: the DuckDB warehouse and
Prefect's run history.
