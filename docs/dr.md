# Disaster recovery

Encrypted Postgres dumps are pushed daily to Backblaze B2 by
`scripts/backup.sh` (see crontab in `scripts/server-bootstrap.sh`). Run this
drill **once before going live** and again after any infrastructure change.

## Files in scope

- `scripts/backup.sh` — `pg_dump | age -r $AGE_RECIPIENT | rclone copy …`
- `scripts/restore-drill.sh` — restores the latest dump into a scratch DB
- `/opt/hisab/backups/*.dump.age` — local 30-day retention

## Drill (do this monthly)

```bash
# 1. Pull the latest dump to your laptop.
scp hisab@<server>:/opt/hisab/backups/$(ssh hisab@<server> 'ls -t /opt/hisab/backups | head -1') /tmp/

# 2. Decrypt with the age private key kept on your laptop (never on the server).
age -d -i ~/.age-key.txt /tmp/hisab-*.dump.age > /tmp/restored.dump

# 3. Restore into a throwaway local DB.
docker run --rm -p 5433:5432 -e POSTGRES_PASSWORD=t -d --name hisab-dr postgres:16-alpine
sleep 5
docker exec -i hisab-dr createdb -U postgres hisab_restore
PGPASSWORD=t pg_restore -h localhost -p 5433 -U postgres -d hisab_restore /tmp/restored.dump

# 4. Spot-check.
PGPASSWORD=t psql -h localhost -p 5433 -U postgres -d hisab_restore -c "
  SELECT COUNT(*) FROM transactions;
  SELECT MAX(occurred_at) FROM transactions;
  SELECT SUM(amount) FILTER (WHERE side='debit')
       - SUM(amount) FILTER (WHERE side='credit') AS net
    FROM postings;
"

# 5. Tear down.
docker rm -f hisab-dr
rm /tmp/hisab-*.dump.age /tmp/restored.dump
```

## Acceptance

- `net` from step 4 is 0 — confirms `∑debits = ∑credits` survived the round-trip.
- `MAX(occurred_at)` is within the last 24h — confirms the cron landed yesterday.

If either fails, **do not** rotate the live DB until the cause is understood.
The backup script supports a manual run:

```bash
ssh hisab@<server> '/opt/hisab/scripts/backup.sh'
```

## Restoring on top of prod

Only do this when prod data is unrecoverable.

```bash
ssh hisab@<server>
cd /opt/hisab
docker compose -f docker-compose.prod.yml down api worker
docker compose -f docker-compose.prod.yml exec postgres dropdb -U hisab hisab
docker compose -f docker-compose.prod.yml exec postgres createdb -U hisab hisab
age -d -i ~/.age-key.txt backups/<file>.dump.age | \
  docker compose -f docker-compose.prod.yml exec -T postgres pg_restore -U hisab -d hisab
docker compose -f docker-compose.prod.yml up -d
```

Then immediately run a smoke pass (open Mini App, check Dashboard totals, check Goals)
before opening for users again.
