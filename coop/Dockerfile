# The co-op server. Built from the top folder of this repo (see docker-compose.yml in the homelab
# repo), because it runs the game's own code from game/ and web/.
FROM python:3.12-slim
WORKDIR /app
COPY coop/requirements.txt coop/
RUN pip install --no-cache-dir -r coop/requirements.txt
COPY game/zombie_defense game/zombie_defense
COPY web/*.py web/
COPY docs/manifest.json docs/
COPY docs/coop/map.png docs/coop/
COPY coop/*.py coop/
RUN useradd --create-home shack
USER shack
EXPOSE 8000
CMD ["python", "coop/server.py"]
