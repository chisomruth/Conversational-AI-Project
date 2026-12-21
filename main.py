import os
from core import DATA_CSV
from dataset.load_data import download_data

if not DATA_CSV.exists():          
    download_data()

from app.gradio_app import demo, THEME, CSS


demo.queue(default_concurrency_limit=4, max_size=20).launch(
    theme=THEME, css=CSS, server_name="0.0.0.0", server_port=int(os.getenv("PORT", 7860))
)