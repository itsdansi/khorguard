


Run command: 
uv init 
uv sync
uv run uvicorn core.main:app --reload


for developers: 

uv sync 

If you deploy using uv:

uv sync --no-dev


## Photo screening

Upload a close-up droppings photo to `POST /api/v1/screening/photo` (try it at http://127.0.0.1:8000/docs). It returns a level (`OK`, `ALERT` or `RETAKE`), a message and the class probabilities. It needs `models/droppings_mobilenet.pt`.

Choose the cut-offs in `ml/fusion.py` on the validation split:

    uv run python -m ml.droppings.evaluate

Run the tests:

    uv run --extra dev python -m pytest
