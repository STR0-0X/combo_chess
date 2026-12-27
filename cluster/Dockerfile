# Build from the folder that holds engine.py:
#   docker build -t combo-selfplay:1 -f cluster/Dockerfile .
FROM python:3.13-slim
WORKDIR /app
COPY engine.py bridge.py lessons.py ./
COPY cluster/selfplay.py cluster/
USER nobody
ENTRYPOINT ["python", "-u", "cluster/selfplay.py"]
CMD ["play", "--games", "25"]
