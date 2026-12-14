import importlib
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
# Use a fake database module if PyMongo isn't installed. These checks don't need MongoDB.
try:
    import pymongo
except ImportError:
    pymongo = types.ModuleType('pymongo')
    pymongo.ASCENDING = 1
    pymongo.MongoClient = object
    errors = types.ModuleType('pymongo.errors')
    errors.PyMongoError = type('PyMongoError', (Exception,), {})
    sys.modules['pymongo'] = pymongo
    sys.modules['pymongo.errors'] = errors
AnimalShelter = importlib.import_module('CRUD_Python_Module').AnimalShelter

def fake_shelter():
    shelter = object.__new__(AnimalShelter)
    shelter.collection = MagicMock()
    return shelter

def test_server_side_page_calls_database_skip_limit_and_sort():
    shelter = fake_shelter()
    options = {'skip':20,'limit':10,'sort':[('name',1),('_id',1)]}
    shelter.search_page({'animal_type':'Dog'}, options)
    shelter.collection.find.assert_called_once_with({'animal_type':'Dog'})
    cursor = shelter.collection.find.return_value
    cursor.sort.assert_called_once_with(options['sort'])
    cursor.sort.return_value.skip.assert_called_once_with(20)
    cursor.sort.return_value.skip.return_value.limit.assert_called_once_with(10)

def test_count_and_breed_aggregation():
    shelter = fake_shelter()
    shelter.count_matches({'animal_type':'Dog'})
    shelter.collection.count_documents.assert_called_once_with({'animal_type':'Dog'})
    shelter.breed_counts({'animal_type':'Dog'})
    pipeline = shelter.collection.aggregate.call_args.args[0]
    assert pipeline[0]['$match'] == {'animal_type':'Dog'}
    assert pipeline[1]['$group']['count'] == {'$sum':1}

def test_indexes_use_named_approved_fields():
    shelter = fake_shelter()
    shelter.create_search_indexes()
    assert shelter.collection.create_index.call_count == 3
    first = shelter.collection.create_index.call_args_list[0]
    assert first.kwargs['name'] == 'animal_filters_idx'
    assert first.args[0] == [
        ('animal_type',1),('sex_upon_outcome',1),('age_upon_outcome_in_weeks',1)]
