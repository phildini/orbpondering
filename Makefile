.PHONY: web-dev web-build web-install license-audit sky-precompute daily-orb tarot-art

web-install:
	cd web && uv sync && npm install && uv run build-css

web-dev:
	cd web && uv run devserver

web-css:
	cd web && uv run watch-css

web-build-css:
	cd web && uv run build-css

license-audit:
	uv run python scripts/license_audit.py --output THIRD_PARTY_NOTICES.md
	cd web && uv run python ../scripts/license_audit.py --output THIRD_PARTY_NOTICES.web.md

sky-precompute:
	uv run python scripts/precompute_sky.py

daily-orb:
	cd web && uv run python manage.py send_daily_orb

tarot-art:
	uv run --with pillow python scripts/fetch_tarot_art.py
