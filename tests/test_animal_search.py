from pathlib import Path
import sys
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from animal_search import build_query, paging, safe_rows, summary_pipeline, summarize, rescue_query

def test_rescue_filters_keep_original_rules():
    assert rescue_query('water')['sex_upon_outcome'] == 'Intact Female'
    assert rescue_query('mountain')['age_upon_outcome_in_weeks'] == {'$gte': 26, '$lte': 156}
    assert rescue_query('reset') == {}

def test_name_is_escaped_not_executed_as_regex():
    assert build_query(name='Amy.*')['name']['$regex'] == r'Amy\.\*'

def test_filters_combine_with_rescue_limits():
    q = build_query('water', animal_type='Dog', min_age=40, max_age=100)
    assert q['age_upon_outcome_in_weeks'] == {'$gte': 40, '$lte': 100}
    assert q['animal_type'] == 'Dog'
    assert build_query('water', animal_type='Cat')['animal_type'] == {'$in': []}
    assert build_query('water', sex='Intact Male')['sex_upon_outcome'] == {'$in': []}

@pytest.mark.parametrize('kwargs', [
    {'category': 'something-else'}, {'name': '$' * 81},
    {'animal_type': {'$ne': 'Dog'}}, {'sex': {'$ne': 'Male'}},
    {'min_age': -1}, {'min_age': 90, 'max_age': 40},
    {'min_age': '12.5'}, {'max_age': 1501},
])
def test_bad_filters_cannot_reach_database(kwargs):
    with pytest.raises(ValueError):
        build_query(**kwargs)

@pytest.mark.parametrize('options', [(0,0,'name','asc'), (-1,10,'name','asc'),
                                     (0,51,'name','asc'), (0,10,'$where','asc'),
                                     (0,10,'name','sideways')])
def test_paging_rejects_bad_values(options):
    with pytest.raises(ValueError):
        paging(*options)

def test_paging_sort_and_limits():
    assert paging(2, 10, 'breed', 'desc') == {
        'skip': 20, 'limit': 10, 'sort': [('breed', -1), ('_id', 1)]}

def test_clean_rows_and_summary():
    assert safe_rows([{'_id':'123','name':'Bella','other':object()}])[0]['name'] == 'Bella'
    assert '_id' not in safe_rows([{'_id':'123'}])[0]
    query = {'animal_type':'Dog'}
    assert summary_pipeline(query)[0] == {'$match':query}
    assert summarize([{'_id':'Lab','count':3},{'_id':None,'count':2}]) == {
        'total':5,'breed_counts':[{'breed':'Lab','count':3},{'breed':'Unknown','count':2}]}
