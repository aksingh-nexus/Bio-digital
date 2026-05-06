# BioDigital Model Explorer

This project includes:

- A React frontend with a left sidebar that lists anatomy models.
- A Python FastAPI backend that provides viewer configuration for the BioDigital embed.
- A viewer panel that updates when the user selects a model.
- Optional support for BioDigital custom widget/bookmark paths via the backend model config.

## Frontend setup

```bash
npm install
npm run dev
```

The React app runs on `http://localhost:5173`.

## Backend setup

```bash
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

The backend runs on `http://127.0.0.1:8000`.

## Environment variables

Create a `.env` file in the project root and add:

```env
BIODIGITAL_DEVELOPER_KEY=YOUR_DEVELOPER_KEY
```

`BIODIGITAL_API_KEY` is also accepted as a fallback for the same developer key.

## Using a BioDigital bookmark/custom view

If you create a highlighted custom view in the BioDigital Human application and expose it through the developer portal widget tab, add that widget path to the model in `backend/main.py`.

Example:

```python
{
    "id": "production/maleAdult/brain",
    "name": "Brain",
    "category": "Nervous System",
    "widget_path": "client/about/glucose_transport_tour.json",
    "highlights": []
}
```

When `widget_path` is present, the frontend loads:

```text
https://human.biodigital.com/widget/?m=<widget_path>&dk=<developer_key>
```

When `widget_path` is `None`, the frontend falls back to:

```text
https://human.biodigital.com/widget/?id=<model_id>&dk=<developer_key>
```

## Available API routes

- `GET /api/health`
- `GET /api/models`
- `GET /api/viewer-config`
- `GET /api/viewer-token`
