FROM python:3.12-slim
WORKDIR /app
RUN pip install fastapi uvicorn jinja2 httpx
COPY . .
EXPOSE 4000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "4000"]
