# Timezone Policy

- Store new MySQL `DATETIME` values as UTC-naive values. This preserves compatibility with the existing MariaDB schema.
- Python API timestamps are emitted as timezone-aware UTC ISO 8601 strings ending in `Z`.
- The business timezone is `Asia/Dhaka`.
- Frontend formatting uses the shared `src/utils/datetime.ts` utilities.
- Existing historical database timestamps are not shifted during migration.
- Reporting date boundaries are converted from Dhaka local dates to UTC database boundaries.
