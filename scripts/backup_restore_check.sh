#!/usr/bin/env bash
# Verifikasi backup & restore PostgreSQL: dump -> restore ke database baru -> bandingkan jumlah baris tiap tabel.
# Pemakaian:  PGHOST=localhost PGPORT=5432 PGUSER=postgres SRC_DB=klinikcare ./scripts/backup_restore_check.sh
# (PGPASSWORD diatur lewat environment bila server meminta password.)
set -euo pipefail
SRC_DB="${SRC_DB:-klinikcare}"
RESTORE_DB="${SRC_DB}_restore_check"
DUMP="$(mktemp /tmp/klinikcare_XXXXXX.dump)"
trap 'rm -f "$DUMP"; psql -d postgres -qc "DROP DATABASE IF EXISTS ${RESTORE_DB};" >/dev/null 2>&1 || true' EXIT

counts() {   # nama_tabel|jumlah_baris, terurut
  psql -d "$1" -Atc "SELECT table_name FROM information_schema.tables WHERE table_schema='public' ORDER BY 1" |
  while read -r t; do echo "$t|$(psql -d "$1" -Atc "SELECT count(*) FROM \"$t\"")"; done
}

echo "[1/4] pg_dump ${SRC_DB}";               pg_dump -Fc -d "$SRC_DB" -f "$DUMP"
echo "[2/4] buat database ${RESTORE_DB}";     psql -d postgres -qc "DROP DATABASE IF EXISTS ${RESTORE_DB};" -c "CREATE DATABASE ${RESTORE_DB};"
echo "[3/4] pg_restore";                      pg_restore --no-owner -d "$RESTORE_DB" "$DUMP"
echo "[4/4] bandingkan jumlah baris"
diff <(counts "$SRC_DB") <(counts "$RESTORE_DB") && echo "HASIL: PASS - semua tabel identik setelah restore ($(counts "$RESTORE_DB" | wc -l) tabel)"
