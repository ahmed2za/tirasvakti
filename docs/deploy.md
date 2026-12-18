# Deploying to a server

The app runs on any Linux machine with Docker. These steps use a small Ubuntu VM (Azure B2ats v2 or B1s, AWS t3.micro, or similar). 1 GB of memory is enough because the server never builds anything: CI builds both images on every push to `main` and pushes them to GitHub Container Registry, tagged with the commit hash and `latest`.

## The machine

Create an Ubuntu 24.04 VM with SSH key login and open ports 22, 80 and 443 in its firewall (on Azure, the network security group). Give it a DNS name: Azure lets you set a free label on the public IP, which gives `<label>.<region>.cloudapp.azure.com`, or point an A record of your own domain at the IP. Caddy needs that name to get a certificate, and it will fail until the name resolves to the machine.

Then, on the VM:

```sh
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"   # log out and back in after this
git clone https://github.com/ahmed2za/tirasvakti.git
cd tirasvakti
cp .env.example .env
```

In `.env`, set a long random `POSTGRES_PASSWORD` (`openssl rand -hex 24` gives one), the shop details, `SITE_ADDRESS` to the DNS name, and `DEMO=true` if this is the public demo. Keep `COOKIE_SECURE=true`.

The server pulls the images without logging in, so they must be public. A new package on GitHub Container Registry may start out private: if `pull` is refused, open the package's settings on GitHub and change its visibility to public.

## Starting it

```sh
docker compose -f compose.yaml -f deploy/compose.prod.yaml up -d --wait
```

Caddy asks Let's Encrypt for a certificate on the first request, and renews it on its own. The certificate lives in the `caddy-data` volume, so don't delete that volume or Let's Encrypt's rate limits may bite.

For the demo, fill the shop once:

```sh
docker compose -f compose.yaml -f deploy/compose.prod.yaml exec api python -m tirasvakti.cli reset-demo
```

For a real shop, create the owner instead (`create-owner`, see the README). `reset-demo` refuses to run unless `DEMO=true`, because it empties every table.

## The daily job

`deploy/daily.sh` dumps the database into `backups/` (it keeps a week), erases customer data older than 30 days, and on the demo wipes the data and fills it again. Add it to cron with `crontab -e`:

```
0 0 * * * $HOME/tirasvakti/deploy/daily.sh >> $HOME/daily.log 2>&1
```

The VM clock is UTC, so this runs at 03:00 in Istanbul. A dump can be restored with `pg_restore --clean`; copy one off the machine now and then, since a backup on the same disk dies with the disk.

## Updating and rolling back

```sh
git pull
docker compose -f compose.yaml -f deploy/compose.prod.yaml pull
docker compose -f compose.yaml -f deploy/compose.prod.yaml up -d --wait
```

The api runs its migrations when it starts. To go back to an earlier build, set `TAG` in `.env` to that commit's full hash and run the last two commands again. Migrations only move forward on start, so a rollback across a migration needs `alembic downgrade` run by hand first.

`docker compose ... logs -f api` shows the api's log, and `/api/health` answers 200 while the database is reachable.

## How the pieces connect

Caddy terminates https and passes requests to nginx, which serves the built frontend and forwards `/api/` to the api. Both proxies have fixed addresses on the compose network. nginx takes the visitor's address from Caddy's `X-Forwarded-For` only (10.247.30.20), and the api takes it only from nginx (10.247.30.10). That chain is what keeps the booking and login rate limits per visitor rather than per proxy. Postgres is published on 127.0.0.1 only and is never reachable from outside.
