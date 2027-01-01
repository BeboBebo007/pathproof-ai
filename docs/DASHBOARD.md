# Local dashboard

Generate a static HTML overview with:

    python -m pathproof.dashboard --db pathproof.db --output dashboard.html

Open the resulting file in your browser. No server, external assets, scripts or network connection are required. The dashboard reads the latest 100 run records from SQLite and does not modify the database. Existing output files are not overwritten. Run IDs and agent names can contain private information: keep the HTML file local. Run status is not an evaluation verdict. This initial dashboard does not display evaluation details or live updates.
