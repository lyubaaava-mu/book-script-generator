FROM python:3.13-slim
WORKDIR /app
COPY requirements-service.txt .
RUN pip install --no-cache-dir -r requirements-service.txt
COPY prompts.py service.py generator.py sources.py config.py ./
COPY pipeline pipeline
COPY books/video-workshop.txt books/video-workshop.txt
RUN python pipeline/search.py --index books/video-workshop.txt
ENV PROMPT_VERSION=v7
CMD ["uvicorn", "service:app", "--host", "0.0.0.0", "--port", "8000"]
