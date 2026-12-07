FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
WORKDIR /app
COPY app.py /app/app.py
RUN groupadd -g 10001 iop && useradd -u 10001 -g 10001 -M iop && mkdir /state && chown 10001:10001 /state
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["python", "/app/app.py"]
