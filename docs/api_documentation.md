# API Documentation

Base URL: `http://127.0.0.1:8000`  
Interactive Swagger UI: `http://127.0.0.1:8000/docs`

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Backend, database, stop/route counts, and Gemini configuration status |
| `GET` | `/api/stops` | List all verified corridor bus stops ordered by route sequence |
| `GET` | `/api/routes` | List all bus routes with verification metadata |
| `GET` | `/api/routes/{route_id}` | Full route detail: ordered stops, segments, schedules, vehicle accessibility |
| `POST` | `/api/journeys/search` | Calculate accessibility-aware journeys (`origin_stop_id`, `destination_stop_id`, `departure_time`, `preferences`) |
| `POST` | `/api/journeys/compare` | Compare scoring & accessibility compatibility across multiple commuter profiles |
| `GET` | `/api/stops/{stop_id}/accessibility` | Stop-level accessibility features + separate route vehicle-level features |
| `GET` | `/api/routes/{route_id}/schedule` | Verified route timetable/frequency records |
| `POST` | `/api/ai/parse-intent` | Gemini structured intent extraction + DB stop resolution |
| `POST` | `/api/ai/chat` | Conversational multilingual Gemini assistant with real backend function calling |
| `GET` | `/api/ai/health` | Gemini config check (`?live=true` executes a genuine live API request) |
| `GET` | `/api/data/status` | Real counts, raw file presence, provenance sources, warnings, and missing data list |
