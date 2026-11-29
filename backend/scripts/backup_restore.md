# Backup and restore runbook

## Layers of protection
| Layer | What it covers | Where |
|---|---|---|
| Neon point-in-time restore / branching | Oops moments in the last hours or days (bad migration, accidental delete). Restore window depends on your Neon plan, so check it in the Neon console and raise it for production. | Neon console |
| Daily encrypted `pg_dump` | Neon account problems, long-ago corruption, leaving Neon | `.github/workflows/db-backup.yml` (30-day artifacts) |
| Per-user export | A user's own copy of their data | `GET /api/export` (Profile > Download my data) |

## Restore a daily backup (practice this once before you need it)
1. Create a **new** Neon branch/project (never restore over production first). Copy its direct connection string.
2. Download the artifact, then decrypt:
   ```bash
   gpg --batch --pinentry-mode loopback --passphrase "$BACKUP_PASSPHRASE" -d platewise-YYYYMMDD.dump.gpg > restore.dump
   ```
3. Restore (client version must be >= server version):
   ```bash
   pg_restore --no-owner --no-privileges --clean --if-exists -d "$RESTORE_URL" restore.dump
   ```
4. Point a staging copy of the API at it (`DATABASE_URL=$RESTORE_URL`) and check `/health/ready` and a login.
5. Only then decide whether to cut production over (change `DATABASE_URL` on Render).

## Before every risky change
Create a Neon branch of production first. Migrations run automatically at API start-up (`AUTO_MIGRATE=1`), so a bad
migration is live as soon as it deploys. Test it on the branch, and keep downgrades in mind: `alembic downgrade -1`.

## Targets to write down
- RPO (how much data you can lose): daily dump = up to 24 h; Neon PITR = minutes within its window.
- RTO (how long recovery takes): a restore of this small database should take minutes; rehearse to know your number.
