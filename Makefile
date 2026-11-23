PY ?= python
SERIES = data/processed/series_semanales

test:        ## pruebas unitarias
	PYTHONPATH=src $(PY) -m pytest -q

qc:          ## reporte de calidad de las series -> reports/qc_series_weekly.md
	$(PY) scripts/05_qc_series.py $(SERIES)/Series209_Solola.csv.gz $(SERIES)/Series209_Zacapa.csv.gz $(SERIES)/Series209_Solola_L8L9.csv.gz $(SERIES)/Series209_Zacapa_L8L9.csv.gz

verify:      ## reconstruye las series con las reglas de la ficha y compara con las entregadas
	$(PY) scripts/06_verify_weekly_rebuild.py $(SERIES)/Series209_Solola.csv.gz Solola
	$(PY) scripts/06_verify_weekly_rebuild.py $(SERIES)/Series209_Zacapa.csv.gz Zacapa

checksums:   ## verifica integridad de los CSV descomprimidos
	cd $(SERIES) && for f in Series209_*.csv.gz; do echo "$$f: $$(zcat $$f | sha256sum | cut -d' ' -f1)"; done; cat ../../CHECKSUMS.sha256
