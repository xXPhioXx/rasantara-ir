import sys
from pathlib import Path
from types import SimpleNamespace
import pandas as pd
from fastapi.testclient import TestClient
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import api


def test_health_without_loading_model():
    response = TestClient(api.app).get('/api/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'online'


def test_search_returns_real_api_shape(monkeypatch):
    result = pd.DataFrame([{'doc_id': 'r1', 'Title': 'Soto Ayam', 'score': .0143,
                            'sumber': 'https://cookpad.com/id/resep/4333507'}])
    recipes = pd.DataFrame([{'doc_id':'r1', 'Title':'Soto Ayam',
                             'Ingredients':'ayam--serai', 'Steps':'rebus--sajikan'}])
    engine = SimpleNamespace(n=8198, df_final=recipes,
                             cari_bahan=lambda q,k: result, methods={'Hybrid':lambda q,k: result})
    monkeypatch.setattr(api, 'get_engine', lambda: engine)
    response = TestClient(api.app).post('/api/search', json={'query':'soto ayam','method':'Hybrid','top_k':5})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data['corpus_size'] == 8198
    assert data['results'][0]['ingredients'] == ['ayam','serai']
    assert data['results'][0]['steps'] == ['rebus','sajikan']
    assert data['results'][0]['score'] == .0143


def test_search_rejects_bad_params():
    client = TestClient(api.app)
    assert client.post('/api/search', json={'query':'','top_k':5}).status_code == 422
    assert client.post('/api/search', json={'query':'soto','top_k':100}).status_code == 422
    assert client.post('/api/search', json={'query':'soto','method':'INVALID'}).status_code == 422
