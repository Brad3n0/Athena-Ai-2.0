"""Bounded numerical expressions. No eval, imports or arbitrary code."""
import ast
import math
import operator
import re

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,
     ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.Pow:operator.pow}
FUNCTIONS={name:getattr(math,name) for name in ("sqrt","sin","cos","tan","asin","acos","atan","log","log10","exp","floor","ceil","radians","degrees")}
FUNCTIONS.update(abs=abs,round=round)
CONSTANTS={"pi":math.pi,"e":math.e,"tau":math.tau}
LIMIT=10**100

def _bounded(n):
    if type(n) not in (int,float) or abs(n)>LIMIT or not math.isfinite(n):
        raise ValueError("Result exceeds the calculator's numeric range.")
    return n

def calculate(expression):
    if not isinstance(expression,str) or not expression.strip() or len(expression)>240:
        raise ValueError("Enter a numeric expression up to 240 characters.")
    text=expression.strip().replace("×","*").replace("÷","/").replace("−","-").replace("^","**")
    text=re.sub(r"\bmath\.(?=[a-z]+\b)","",text)
    try:
        tree=ast.parse(text,mode="eval")
        if sum(1 for _ in ast.walk(tree))>100:raise ValueError("Expression is too complex.")
        def visit(node):
            if isinstance(node,ast.Constant) and type(node.value) in (int,float):return _bounded(node.value)
            if isinstance(node,ast.Name) and node.id in CONSTANTS:return CONSTANTS[node.id]
            if isinstance(node,ast.UnaryOp) and type(node.op) in (ast.UAdd,ast.USub):
                n=visit(node.operand);return n if isinstance(node.op,ast.UAdd) else -n
            if isinstance(node,ast.BinOp) and type(node.op) in OPS:
                a,b=visit(node.left),visit(node.right)
                if isinstance(node.op,ast.Pow) and (abs(b)>100 or (abs(a)>1 and b>0 and b*math.log10(abs(a))>100)):
                    raise ValueError("Exponent is too large.")
                return _bounded(OPS[type(node.op)](a,b))
            if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in FUNCTIONS and not node.keywords and 1<=len(node.args)<=2:
                args=[visit(x) for x in node.args]
                if node.func.id=="round" and len(args)==2 and (type(args[1]) is not int or abs(args[1])>100):raise ValueError("Rounding precision out of range.")
                return _bounded(FUNCTIONS[node.func.id](*args))
            raise ValueError("Only numeric arithmetic and supported math functions are allowed.")
        return {"expression":expression,"result":visit(tree.body),"verified":True}
    except (SyntaxError,ArithmeticError,TypeError,RecursionError) as exc:
        raise ValueError("Invalid calculation or mathematical domain.") from exc

def explicit_expression(text):
    if not isinstance(text,str) or "\n" in text:return None
    m=re.fullmatch(r"\s*(?:/calc\s+|calculate\s+|what(?:'s| is)\s+)?(.+?)\s*\??\s*",text,re.I)
    if not m:return None
    expr=m.group(1)
    if len(expr)>240 or not re.search(r"\d|(?:pi|tau)\b",expr):return None
    if not re.fullmatch(r"[0-9a-zA-Z_+\-*/%^().,\s×÷−]+",expr):return None
    words=re.findall(r"[a-zA-Z_]+",expr)
    if any(w not in FUNCTIONS and w not in CONSTANTS and w!="math" for w in words):return None
    if not re.search(r"[+\-*/%^×÷−(]",expr):return None
    return expr
