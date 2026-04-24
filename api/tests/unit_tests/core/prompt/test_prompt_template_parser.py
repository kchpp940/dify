import pytest

from core.prompt.utils.prompt_template_parser import (
    PromptTemplateParser,
    TemplateVariableNotFoundError,
)


class TestPromptTemplateParser:
    def test_init_extracts_variable_keys(self):
        template = "Hello {{name}}, you are {{age}} years old."
        parser = PromptTemplateParser(template=template)
        assert parser.variable_keys == ["name", "age"]

    def test_init_with_special_variables(self):
        template = "Context: {{#context#}}, Query: {{#query#}}, Histories: {{#histories#}}"
        parser = PromptTemplateParser(template=template)
        assert parser.variable_keys == ["#context#", "#query#", "#histories#"]

    def test_init_with_variable_tmpl(self):
        template = "Hello {{#node.name#}}, you are {{#node.age#}} years old."
        parser = PromptTemplateParser(template=template, with_variable_tmpl=True)
        assert parser.variable_keys == ["#node.name#", "#node.age#"]

    def test_format_replaces_variables(self):
        template = "Hello {{name}}, you are {{age}} years old."
        parser = PromptTemplateParser(template=template)
        result = parser.format({"name": "John", "age": "30"})
        assert result == "Hello John, you are 30 years old."

    def test_format_keeps_unknown_variables_by_default(self):
        template = "Hello {{name}}, you are {{age}} years old."
        parser = PromptTemplateParser(template=template)
        result = parser.format({"name": "John"})
        assert result == "Hello John, you are {age} years old."

    def test_format_strict_raises_error_for_missing_variable(self):
        template = "Hello {{name}}, you are {{age}} years old."
        parser = PromptTemplateParser(template=template)
        with pytest.raises(TemplateVariableNotFoundError) as exc_info:
            parser.format({"name": "John"}, strict=True)
        assert exc_info.value.variable_name == "age"
        assert "age" in str(exc_info.value)

    def test_format_strict_raises_error_for_first_missing_variable(self):
        template = "Hello {{name}}, you are {{age}} years old."
        parser = PromptTemplateParser(template=template)
        with pytest.raises(TemplateVariableNotFoundError) as exc_info:
            parser.format({}, strict=True)
        assert exc_info.value.variable_name == "name"

    def test_format_strict_succeeds_with_all_variables(self):
        template = "Hello {{name}}, you are {{age}} years old."
        parser = PromptTemplateParser(template=template)
        result = parser.format({"name": "John", "age": "30"}, strict=True)
        assert result == "Hello John, you are 30 years old."

    def test_format_with_special_variables(self):
        template = "Context: {{#context#}}, Query: {{#query#}}"
        parser = PromptTemplateParser(template=template)
        result = parser.format({"#context#": "test context", "#query#": "test query"})
        assert result == "Context: test context, Query: test query"

    def test_format_with_variable_tmpl(self):
        template = "Hello {{#node.name#}}, you are {{#node.age#}} years old."
        parser = PromptTemplateParser(template=template, with_variable_tmpl=True)
        result = parser.format({"#node.name#": "John", "#node.age#": "30"})
        assert result == "Hello John, you are 30 years old."

    def test_format_strict_with_variable_tmpl_raises_error(self):
        template = "Hello {{#node.name#}}, you are {{#node.age#}} years old."
        parser = PromptTemplateParser(template=template, with_variable_tmpl=True)
        with pytest.raises(TemplateVariableNotFoundError) as exc_info:
            parser.format({"#node.name#": "John"}, strict=True)
        assert exc_info.value.variable_name == "#node.age#"

    def test_remove_template_variables(self):
        template = "Hello {{name}}, you are {{age}} years old."
        result = PromptTemplateParser.remove_template_variables(template)
        assert result == "Hello {name}, you are {age} years old."

    def test_remove_template_variables_with_variable_tmpl(self):
        template = "Hello {{#node.name#}}, you are {{#node.age#}} years old."
        result = PromptTemplateParser.remove_template_variables(template, with_variable_tmpl=True)
        assert result == "Hello {#node.name#}, you are {#node.age#} years old."

    def test_format_empty_template(self):
        parser = PromptTemplateParser(template="")
        result = parser.format({})
        assert result == ""

    def test_format_template_without_variables(self):
        template = "Hello, world!"
        parser = PromptTemplateParser(template=template)
        result = parser.format({})
        assert result == "Hello, world!"

    def test_format_strict_template_without_variables(self):
        template = "Hello, world!"
        parser = PromptTemplateParser(template=template)
        result = parser.format({}, strict=True)
        assert result == "Hello, world!"


class TestTemplateVariableNotFoundError:
    def test_exception_stores_variable_name(self):
        exc = TemplateVariableNotFoundError("test_var")
        assert exc.variable_name == "test_var"

    def test_exception_message_contains_variable_name(self):
        exc = TemplateVariableNotFoundError("test_var")
        assert "test_var" in str(exc)
        assert "{{test_var}}" in str(exc)
