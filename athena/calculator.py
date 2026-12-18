"""Bounded numerical expressions. No eval, imports or arbitrary code."""
import ast
import math
import operator
from fractions import Fraction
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
        # Preserve decimal literals through ordinary arithmetic. Convert only
        # once at the JSON boundary. Scientific functions retain their own rules.
        if re.fullmatch(r"[0-9.()+*/\s-]+",text) and not any(isinstance(n,(ast.Pow,ast.FloorDiv)) for n in ast.walk(tree)):
            def exact(node):
                if isinstance(node,ast.Constant) and type(node.value) in (int,float):
                    n = Fraction(ast.get_source_segment(text,node))
                elif isinstance(node,ast.UnaryOp) and type(node.op) in (ast.UAdd,ast.USub):
                    n=exact(node.operand)
                    if isinstance(node.op,ast.USub):
                        n=-n
                elif isinstance(node,ast.BinOp) and type(node.op) in (ast.Add,ast.Sub,ast.Mult,ast.Div):
                    n=OPS[type(node.op)](exact(node.left),exact(node.right))
                else:
                    raise ValueError("Only numeric arithmetic is supported.")
                if abs(n)>LIMIT:
                    raise ValueError("Result exceeds the calculator's numeric range.")
                return n
            fraction=exact(tree.body)
            result=int(fraction) if fraction.denominator==1 else float(fraction)
            return {"expression":expression,"result":_bounded(result),"verified":True}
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

NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"

def percentage_expression(text):
    """Only unambiguous percentage requests. Preserve modulo in regular expressions."""
    match = re.fullmatch(
        rf"\s*(?:what(?:['’]s| is)|calculate|how much is)?\s*({NUMBER})\s*(?:%|percent)\s+(of|off)\s+({NUMBER})\s*[?.!]?\s*",
        text, re.I)
    if not match:
        return None
    pct, op, base = (s.replace(",", "") for s in match.groups())
    if op.lower()=="off":
        return f"{base} * (100 - {pct}) / 100"
    return f"{base} * {pct} / 100"


def continued_expression(text, history):
    """Recompute the preceding direct calculation before accepting a follow-up."""
    if len(history)<3 or not isinstance(text,str) or len(text)>100:
        return None
    m = re.fullmatch(rf"\s*(?:and |then )?(plus|minus|times|divided by|multiply by|divide by|add|subtract)\s+({NUMBER})[?! ]*", text, re.I)
    if not m:
        return None
    previous, answer = history[-3:-1]
    if not isinstance(previous,dict) or not isinstance(answer,dict) or previous.get("role")!="user" or answer.get("role")!="assistant":
        return None
    expression = explicit_expression(previous.get("content"))
    if not expression:
        return None
    try:
        value = calculate(expression)["result"]
    except ValueError:
        return None
    if str(answer.get("content","")).strip() != f"{expression} = {value}":
        return None
    op = {"plus":"+","add":"+","minus":"-","subtract":"-","times":"*","multiply by":"*","divided by":"/","divide by":"/"}[m[1].lower()]
    return f"{value} {op} {m[2].replace(',', '')}"


def explicit_expression(text):
    if not isinstance(text,str) or len(text)>300 or "\n" in text:return None
    if percentage := percentage_expression(text):return percentage
    m=re.fullmatch(r"\s*(?:/calc\s+|calculate\s+|what(?:'s| is)\s+)?(.+?)\s*\??\s*",text,re.I)
    if not m:return None
    expr=m.group(1)
    if len(expr)>240 or not re.search(r"\d|(?:pi|tau)\b",expr):return None
    if not re.fullmatch(r"[0-9a-zA-Z_+\-*/%^().,\s×÷−]+",expr):return None
    words=re.findall(r"[a-zA-Z_]+",expr)
    if any(w not in FUNCTIONS and w not in CONSTANTS and w!="math" for w in words):return None
    if not re.search(r"[+\-*/%^×÷−(]",expr):return None
    return expr
