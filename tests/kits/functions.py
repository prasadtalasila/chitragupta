import ast

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)


def functions(node, scope=(), nested=False):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, FUNCTIONS):
            yield ".".join((*scope, child.name)), child, nested
            yield from functions(child, (*scope, child.name), nested=True)
        elif isinstance(child, ast.ClassDef):
            yield from functions(child, (*scope, child.name), nested)
        else:
            yield from functions(child, scope, nested)


def body_of(function):
    body = function.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        return body[1:]
    return body


def statements_in(body):
    return sum(isinstance(node, ast.stmt) for part in body for node in ast.walk(part))


def every_subclass(cls):
    for sub in cls.__subclasses__():
        yield sub
        yield from every_subclass(sub)
