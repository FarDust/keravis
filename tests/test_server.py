import json

import cv2
import numpy as np
import pytest

from keravis.server import create_app
from keravis.settings import Settings


@pytest.fixture
def client(repository):
    return create_app(Settings(root=repository)).test_client()


@pytest.mark.parametrize(
    "url",
    [
        "/",
        "/static/index.js",
        "/assets/js/index_modules/index_config.js",
        "/img/curve-image.jpg",
        "/logs/history/network-15710789973530844.json",
    ],
)
def test_page_files(client, url):
    response = client.get(url)
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "public, max-age=0"


def test_page_with_another_data_folder(tmp_path):
    (tmp_path / "data.json").write_text('{"data": []}')
    client = create_app(Settings(root=tmp_path)).test_client()
    for url in (
        "/",
        "/static/index.js",
        "/assets/js/index_modules/index_config.js",
        "/img/curve-image.jpg",
        "/data/data.json",
    ):
        assert client.get(url).status_code == 200


@pytest.mark.parametrize(
    "url, file",
    [
        ("/data/data.json", "data.json"),
        (
            "/game_data/game_5_15710792583632924.json",
            "game_data/game_5_15710792583632924.json",
        ),
        (
            "/network/network-15710789973530844.json",
            "logs/history/network-15710789973530844.json",
        ),
    ],
)
def test_json_files(client, repository, url, file):
    assert json.loads(client.get(url).data) == json.loads(
        (repository / file).read_text()
    )


def test_image_of_a_layer(client):
    layer = np.linspace(0, 1, 400).reshape(1, 20, 20).tolist()
    response = client.post("/image", json=layer)
    assert response.mimetype == "image/png"
    assert "tooltip.png" in response.headers["Content-Disposition"]
    picture = cv2.imdecode(np.frombuffer(response.data, np.uint8), cv2.IMREAD_COLOR)
    assert picture.shape[0] == pytest.approx(picture.shape[1], rel=0.01)
    # The "hot" colours go from black to white.
    middle = picture.shape[0] // 40
    assert picture[middle * 2, middle * 2].max() < 60
    assert picture[-middle * 2, -middle * 2].min() > 200
