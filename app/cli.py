"""Manual OGD CSV importer; data must have explicit resource URL and license metadata.

Usage: python -m app.cli ingest-ogd --file path.csv --dataset-id ogd-example
    --title 'Example indicator' --publisher 'Government agency' \
    --source-url https://data.gov.in/resource/... --year-column year --value-column value \
    --unit count
"""
import argparse
import asyncio
import sys
import csv
import io
from urllib.parse import urlparse
from .db import Base, engine, SessionLocal
from .service import ingest
from .connectors.world_bank import INDICATORS, fetch_indicator
from .worldbank_refresh import refresh

GODL = 'https://data.gov.in/Godl'


def run(argv=None):
    parser = argparse.ArgumentParser(description='OpenEvidence data ingestion CLI')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('refresh-worldbank', help='Load or refresh all three India indicators')
    p = commands.add_parser('ingest-ogd', help='Import a previously downloaded OGD India CSV file')
    for key in ('file', 'dataset-id', 'title', 'publisher', 'source-url', 'year-column', 'value-column', 'unit'):
        p.add_argument('--' + key, required=True)
    p.add_argument('--notes', default='Source-specific metadata and applicability require human verification.')
    args = parser.parse_args(argv)
    if args.command == 'refresh-worldbank':
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            try:
                results = asyncio.run(refresh(session, tuple(INDICATORS), fetch_indicator))
            except Exception as error:
                sys.exit(f'World Bank refresh failed ({error}). Previously saved data was kept.')
        for result in results:
            status = 'new snapshot' if result['changed'] else 'unchanged snapshot'
            print(f"{result['dataset_id']}: {status} ({result['validation']['valid_rows']} rows)")
        return
    if args.command == 'ingest-ogd':
        parsed = urlparse(args.source_url)
        if parsed.scheme != 'https' or parsed.hostname not in ('data.gov.in', 'www.data.gov.in'):
            parser.error('--source-url must be an official https://data.gov.in resource URL')
        if not args.dataset_id.startswith('ogd-') or not args.dataset_id.replace('-', '').isalnum():
            parser.error('Use a safe, unique --dataset-id starting with ogd-')
        with open(args.file, 'rb') as source:
            data = source.read(10_000_001)
        if len(data) > 10_000_000:
            parser.error('CSV exceeds 10 MB limit')
        try:
            records = list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))
            rows = [{'year': item[args.year_column], 'value': item[args.value_column]} for item in records]
        except (KeyError, UnicodeError, csv.Error) as error:
            parser.error(f'Invalid CSV: {error}')
        Base.metadata.create_all(bind=engine)
        with SessionLocal() as session:
            result = ingest(session, dataset_id=args.dataset_id, title=args.title, publisher=args.publisher,
                            source_url=args.source_url, license_name='Government Open Data License – India (GODL)',
                            license_url=GODL, license_status='declared_not_independently_verified',
                            unit=args.unit, notes=args.notes, payload=data, rows=rows)
        print('Imported:', result)


if __name__ == '__main__':
    run()
