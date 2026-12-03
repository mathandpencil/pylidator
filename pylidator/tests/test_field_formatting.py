import unittest

import pylidator
from pylidator.exceptions import ContextNotAvailableError

from functools import wraps


def child_generator(obj):
    for row in obj.children:
        yield row


class TestObj(object):
    def __init__(self, returns):
        self.it_happened = False
        self.returns = returns
        self.children = []


@pylidator.validator(of="base_obj")
def validate_parent(obj):
    obj.it_happened = True
    return obj.returns


@pylidator.validator(of="child_obj")
def validate_child(obj_child):
    obj_child.it_happened = True
    return obj_child.returns


@pylidator.validator(of="base_obj", requires="constants_service")
def validate_parent_with_constants_service(obj_child, constants_service):
    obj_child.it_happened = True
    return obj_child.returns


class MyContext:
    pass


def _provide_base_obj(base_obj):
    yield base_obj, None


def _provide_child_obj(base_obj):
    for i, c in enumerate(base_obj.children):
        yield c, {"description": "Child {}".format(i)}


_providers = {"base_obj": _provide_base_obj, "child_obj": _provide_child_obj}


class Tests(unittest.TestCase):
    def test_field_name_mapper_with_children_changes_field_name(self):
        def _custom_field_name_mapper(obj, field_name):
            return field_name + "_mapped"

        data = TestObj(returns={"field1": ["Error 1", "Error 2"], "field2": "Error 3"})

        data.children.append(TestObj(returns={"field1": "Broken"}))
        data.children.append(TestObj(returns={"field1": ["Error 1", "Error 2"], "field2": "Error 3"}))
        data.children.append(TestObj(returns=None))

        ret = pylidator.validate(
            data,
            {pylidator.ERROR: [validate_parent, validate_child]},
            providers=_providers,
            field_name_mapper=_custom_field_name_mapper,
        )

        self.assertEqual(
            [
                {
                    "field": "field1",
                    "level": "ERROR",
                    "message": "field1_mapped: ['Error 1', 'Error 2']",
                    "validation_type": None,
                    "verbose_name": "field1_mapped",
                },
                {
                    "field": "field2",
                    "level": "ERROR",
                    "message": "field2_mapped: Error 3",
                    "validation_type": None,
                    "verbose_name": "field2_mapped",
                },
                {
                    "description": "Child 0",
                    "field": "field1",
                    "level": "ERROR",
                    "message": "field1_mapped: Broken",
                    "validation_type": None,
                    "verbose_name": "field1_mapped",
                },
                {
                    "description": "Child 1",
                    "field": "field1",
                    "level": "ERROR",
                    "message": "field1_mapped: ['Error 1', 'Error 2']",
                    "validation_type": None,
                    "verbose_name": "field1_mapped",
                },
                {
                    "description": "Child 1",
                    "field": "field2",
                    "level": "ERROR",
                    "message": "field2_mapped: Error 3",
                    "validation_type": None,
                    "verbose_name": "field2_mapped",
                },
            ],
            ret.get_full_results(),
        )


    def test_list_of_dicts_without_field_name_mapper_uses_titlecased_field_name(self):
        data = TestObj(returns=[{"first_name": "Required."}, "Not a field error."])
        data.children.append(TestObj(returns=[{"birth_date": "Too early."}]))

        ret = pylidator.validate(data, {pylidator.ERROR: [validate_parent, validate_child]}, providers=_providers)

        self.assertEqual(
            [
                {
                    "field": "first_name",
                    "level": "ERROR",
                    "message": "First Name: Required.",
                    "validation_type": None,
                    "verbose_name": "First Name",
                },
                {"level": "ERROR", "message": "Not a field error.", "validation_type": None},
                {
                    "description": "Child 0",
                    "field": "birth_date",
                    "level": "ERROR",
                    "message": "Birth Date: Too early.",
                    "validation_type": None,
                    "verbose_name": "Birth Date",
                },
            ],
            ret.get_full_results(),
        )

    def test_list_of_dicts_matches_dict_result_without_field_name_mapper(self):
        as_dict = pylidator.validate(
            TestObj(returns={"first_name": "Required."}), {pylidator.ERROR: [validate_parent]}, providers=_providers
        )
        as_list = pylidator.validate(
            TestObj(returns=[{"first_name": "Required."}]), {pylidator.ERROR: [validate_parent]}, providers=_providers
        )

        self.assertEqual(as_dict.get_full_results(), as_list.get_full_results())

    def test_list_of_dicts_without_field_name_mapper_can_omit_field_name_from_message(self):
        ret = pylidator.validate(
            TestObj(returns=[{"first_name": "Required."}]),
            {pylidator.ERROR: [validate_parent]},
            providers=_providers,
            include_field_name_in_message=False,
        )

        self.assertEqual(["Required."], ret.get_error_messages())
        self.assertEqual({"ERROR": {"first_name": ["Required."]}}, ret.get_django_validation_formatted_errors())

    def test_list_of_dicts_with_field_name_mapper_changes_field_name(self):
        def _custom_field_name_mapper(obj, field_name):
            return field_name + "_mapped"

        ret = pylidator.validate(
            TestObj(returns=[{"field1": "Broken"}]),
            {pylidator.ERROR: [validate_parent]},
            providers=_providers,
            field_name_mapper=_custom_field_name_mapper,
        )

        self.assertEqual(["field1_mapped: Broken"], ret.get_error_messages())

    def test_list_of_dicts_falls_back_when_field_name_mapper_returns_none(self):
        ret = pylidator.validate(
            TestObj(returns=[{"first_name": "Required."}]),
            {pylidator.ERROR: [validate_parent]},
            providers=_providers,
            field_name_mapper=lambda obj, field_name: None,
        )

        self.assertEqual(["First Name: Required."], ret.get_error_messages())
