# Course "Python in Industrial Environment"

## Lab #4

**Author:** Wu Yong  
**Group:** MiKN  
**Instructor:** Kiryl Atrokhau  
**Topic:** Task tracker  
**Level:** satisfactory (work in progress)  
**Application:** not deployed yet  
**Repository:** https://github.com/mikofa/py4_wuyong

## What is implemented

- Project skeleton: application package, `requirements.txt`, `.gitignore`
- A minimal FastAPI application with one health route

## Running on your computer

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000> — the service answers with a short JSON payload.

## Deployment

Not deployed yet. The service will be published on Render at the "good" level.
