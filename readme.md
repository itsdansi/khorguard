


Run command: 

uvicorn core.main:app --reload


for developers: 

uv sync 

If you deploy using uv:

uv sync --no-dev


## Photo screening

Upload a close-up droppings photo to `POST /api/v1/screening/photo` (try it at http://127.0.0.1:8000/docs). It returns a level (`OK`, `ALERT` or `RETAKE`), a message and the class probabilities. It needs `models/droppings_mobilenet.pt`.

## Photo and sound screening

Upload a droppings photo and, optionally, a recording of the birds to `POST /api/v1/screening`. The recording must be a 16-bit WAV at 16 kHz or higher, at least 3 seconds long (only the first 60 seconds are used). The level can also be `HIGH ALERT` or `WARNING`. Sound needs `models/sound_cnn.pt`:

    uv run python -m ml.sound.train

## Video screening

One video can replace both files: hold the camera over one dropping for 5 seconds, then record near the birds for about 10 seconds. Upload it to `POST /api/v1/screening/video` or choose "One video" in the demo. The sharpest frame of each of the first 5 seconds goes to the photo model and the later sound goes to the sound model. There is no separate video model, and accuracy on video has not been measured. A video of birds walking around will not work.

## Cut-offs and tests

Choose the cut-offs in `ml/fusion.py` on the validation split:

    uv run python -m ml.droppings.evaluate
    uv run python -m ml.sound.evaluate

Run the tests:

    uv run --extra dev python -m pytest

## Demo

    uv run --extra demo streamlit run streamlit_app.py

Upload a droppings photo, then record or upload the birds' sound if you have it. To see how the app handles poor or unrelated input:

    uv run python -m scripts.check_bad_inputs [unrelated photos ...]
