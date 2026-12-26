#!/usr/bin/env python3
# termnum.py 统一入口：C小整数运算 + Rust格式化 + Python大数/解析/工具
import ctypes
import os
import sys
import math
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
C_LIB = os.path.join(HERE, "libnumcore.so")
RS_LIB = os.path.join(HERE, "libtermnum_fmt.so")

if not os.path.exists(C_LIB):
    print("缺少 libnumcore.so，先在当前目录 make")
    sys.exit(1)

libc = ctypes.CDLL(C_LIB)
for fn in ["add_ll", "sub_ll", "mul_ll", "div_ll", "and_ll", "or_ll", "xor_ll"]:
    f = getattr(libc, fn)
    f.argtypes = [ctypes.c_longlong, ctypes.c_longlong]
    f.restype = ctypes.c_longlong
for fn in ["shl_ll", "shr_ll"]:
    f = getattr(libc, fn)
    f.argtypes = [ctypes.c_longlong, ctypes.c_int]
    f.restype = ctypes.c_longlong

has_rs = os.path.exists(RS_LIB)
if has_rs:
    librs = ctypes.CDLL(RS_LIB)
    for fn in ["fmt_hex", "fmt_bin", "fmt_i64"]:
        f = getattr(librs, fn)
        f.argtypes = [ctypes.c_longlong]
        f.restype = ctypes.c_void_p
    librs.free_str.argtypes = [ctypes.c_void_p]
    librs.free_str.restype = None

LL_MIN = -(1 << 63)
LL_MAX = (1 << 63) - 1

def in_ll(v):
    return LL_MIN <= v <= LL_MAX

def rs_fmt(fn, v):
    if not has_rs or not in_ll(v):
        return None
    ptr = getattr(librs, fn)(v)
    s = ctypes.cast(ptr, ctypes.c_char_p).value.decode()
    librs.free_str(ptr)
    return s

class Lexer:
    def __init__(self, s):
        self.s = s
        self.i = 0
        self.n = len(s)

    def skip(self):
        while self.i < self.n and self.s[self.i].isspace():
            self.i += 1

    def next_token(self):
        self.skip()
        if self.i >= self.n:
            return ("EOF", None)
        c = self.s[self.i]
        if c.isdigit():
            start = self.i
            if c == '0' and self.i + 1 < self.n and self.s[self.i+1] in 'xXbB':
                self.i += 2
                while self.i < self.n and self.s[self.i].isalnum():
                    self.i += 1
            else:
                while self.i < self.n and self.s[self.i].isdigit():
                    self.i += 1
            return ("NUM", self.s[start:self.i])
        if self.s[self.i:self.i+2] in ("<<", ">>"):
            t = self.s[self.i:self.i+2]
            self.i += 2
            return ("OP", t)
        if c in "+-*/&|^()":
            self.i += 1
            return ("OP", c)
        raise ValueError("bad char: " + c)

class Parser:
    def __init__(self, s):
        self.lx = Lexer(s)
        self.cur = self.lx.next_token()

    def eat(self, typ=None, val=None):
        t, v = self.cur
        if typ and t != typ:
            raise ValueError("expected %s got %s" % (typ, t))
        if val and v != val:
            raise ValueError("expected %s got %s" % (val, v))
        self.cur = self.lx.next_token()
        return v

    def parse(self):
        v = self.expr()
        if self.cur[0] != "EOF":
            raise ValueError("trailing token " + str(self.cur))
        return v

    def expr(self):
        v = self.term()
        while self.cur[0] == "OP" and self.cur[1] in "+-|^":
            op = self.eat("OP")
            r = self.term()
            v = apply_op(op, v, r)
        return v

    def term(self):
        v = self.factor()
        while self.cur[0] == "OP" and self.cur[1] in "*/&<<>>":
            op = self.eat("OP")
            r = self.factor()
            v = apply_op(op, v, r)
        return v

    def factor(self):
        if self.cur[0] == "OP" and self.cur[1] == "(":
            self.eat("OP", "(")
            v = self.expr()
            self.eat("OP", ")")
            return v
        if self.cur[0] == "OP" and self.cur[1] == "-":
            self.eat("OP", "-")
            return -self.factor()
        if self.cur[0] == "NUM":
            tok = self.eat("NUM")
            if tok.lower().startswith("0x"):
                return int(tok, 16)
            if tok.lower().startswith("0b"):
                return int(tok, 2)
            return int(tok, 10)
        raise ValueError("unexpected token " + str(self.cur))

def apply_op(op, a, b):
    if op in ("+", "-", "*", "/") and in_ll(a) and in_ll(b):
        if op == "+": return libc.add_ll(a, b)
        if op == "-": return libc.sub_ll(a, b)
        if op == "*": return libc.mul_ll(a, b)
        if op == "/":
            if b == 0: raise ValueError("div by zero")
            return libc.div_ll(a, b)
    if op in ("&", "|", "^") and in_ll(a) and in_ll(b):
        if op == "&": return libc.and_ll(a, b)
        if op == "|": return libc.or_ll(a, b)
        if op == "^": return libc.xor_ll(a, b)
    if op in ("<<", ">>") and in_ll(a) and in_ll(b):
        if op == "<<": return libc.shl_ll(a, int(b))
        if op == ">>": return libc.shr_ll(a, int(b))
    if op == "+": return a + b
    if op == "-": return a - b
    if op == "*": return a * b
    if op == "/":
        if b == 0: raise ValueError("div by zero")
        return a // b
    if op == "&": return a & b
    if op == "|": return a | b
    if op == "^": return a ^ b
    if op == "<<": return a << int(b)
    if op == ">>": return a >> int(b)
    raise ValueError("unknown op " + op)

def format_result(v):
    h = rs_fmt("fmt_hex", v)
    b = rs_fmt("fmt_bin", v)
    if h is None:
        if v >= 0:
            h = hex(v)
            b = format(v & 0xFFFFFFFF, "032b") if v < (1 << 32) else "big: " + str(v)
        else:
            h = "-" + hex(-v)
            b = "neg"
    return f"{v}  {h}  bin:{b}"

def run_bench():
    import time
    N = 10000
    t0 = time.perf_counter()
    for i in range(N):
        a = i % 10000
        b = (i * 3) % 10000
    t1 = time.perf_counter()
    for i in range(N):
        v = libc.add_ll(a, b)
    t2 = time.perf_counter()
    for i in range(N):
        rs_fmt("fmt_hex", v)
        rs_fmt("fmt_bin", v)
    t3 = time.perf_counter()
    print(f"bench {N} 次:")
    print(f"  Python 准备: {(t1-t0)*1000:.2f} ms")
    print(f"  C 运算:      {(t2-t1)*1000:.2f} ms")
    print(f"  Rust 格式化: {(t3-t2)*1000:.2f} ms")
    print(f"  总计:        {(t3-t0)*1000:.2f} ms")

def cmd_help():
    print("""TermNum 命令:
  直接输入表达式       5+5-4, (2+3)*4, 0x10+0x20
  sci <op> <x> [y]     sin cos tan log exp sqrt pow
  cs <val>             十进制/0x/0b 互转 + B/KB/MB/GB
  ai <sizeMB> <bits>   估算 AI 模型参数量, bits=32/16/8/4
  land <半径里>        方圆N里铺草坪估算
  dot a1,a2 b1,b2      向量点积
  guess <val>          猜数值/字节可能是什么 (ASCII / 文件头 / 代码特征)
  code print <txt>     生成 C/Python/Rust 打印代码
  code binary <bits>   把二进制解释成文本/文件头并猜语言特征
  code hex <bytes>     同上，按十六进制
  color #RRGGBB | r g b  色号转 RGB/HEX/ARGB/二进制，并给 C/CSS/Rust 写法
  color name <name>    按颜色名查色值
  probe <lang> <text>  调本机编译器试编译 C/Rust/Python/asm，查看产物头
  probe bin <hex>      检查一段 hex 是不是 ELF 等
  mem 4MB | mem fb 1920 1080  内存/页数/帧缓冲换算
  bench                测速
  ;                    分号分隔批量任务
  help                 帮助
  about                版本与说明
  q                    退出""")

def cmd_sci(args):
    if len(args) < 2:
        print("用法: sci <sin|cos|tan|log|exp|sqrt|pow> <x> [y]")
        return
    op = args[0].lower()
    x = float(args[1])
    if op == 'sin': print(math.sin(x))
    elif op == 'cos': print(math.cos(x))
    elif op == 'tan': print(math.tan(x))
    elif op == 'log': print(math.log(x))
    elif op == 'exp': print(math.exp(x))
    elif op == 'sqrt': print(math.sqrt(x))
    elif op == 'pow':
        if len(args) < 3:
            print("pow 需要两个数")
            return
        print(math.pow(x, float(args[2])))
    else:
        print("不认识的 sci 操作")

def cmd_cs(args):
    if not args:
        print("用法: cs <val>，可写 123, 0x7B, 0b1111011")
        return
    t = args[0]
    try:
        if t.lower().startswith('0x'): v = int(t, 16)
        elif t.lower().startswith('0b'): v = int(t, 2)
        else: v = int(t, 10)
    except ValueError:
        print("不是数字"); return
    print("dec:", v)
    print("hex: 0x%X" % v)
    print("bin:", bin(v)[2:])
    print("ASCII:", chr(v) if 32 <= v < 127 else "(不可打印)")
    print("bytes: %.6f KB / %.9f MB / %.12f GB" % (v/1024, v/1024/1024, v/1024/1024/1024))

def cmd_ai(args):
    if len(args) < 2:
        print("用法: ai <sizeMB> <bits>，bits=32/16/8/4")
        return
    try:
        mb = float(args[0]); bits = float(args[1])
    except ValueError:
        print("用法: ai <sizeMB> <bits>，例如 ai 10 16"); return
    if mb <= 0 or bits <= 0:
        print("sizeMB 和 bits 必须大于 0"); return
    bytes_total = mb * 1024 * 1024
    params = bytes_total * 8 / bits
    print("模型大小: %.2f MB (%.0f 字节)" % (mb, bytes_total))
    print("精度: %.0f bit" % bits)
    print("估算参数量: %.6f 亿 (%.4f B)" % (params / 1e8, params / 1e9))
    print("详细: %.0f 个参数" % params)
    if mb < 50:
        print("吐槽: %.1f MB 的 AI 也太袖珍了吧，真训练出来通常几百 MB 起步。" % mb)
    elif mb < 500:
        print("吐槽: 这个大小像个迷你小模型。")
    if bits not in (32, 16, 8, 4):
        print("吐槽: 精度 %.0f bit 不太常见，一般是 32/16/8/4。" % bits)

def cmd_land(args):
    if not args:
        print("用法: land <半径里>，1里≈500米")
        return
    try:
        li = float(args[0])
    except ValueError:
        print("用法: land <半径里>，例如 land 10"); return
    if li <= 0:
        print("半径必须大于 0"); return
    r = li * 500.0
    area = math.pi * r * r
    piece_side = 0.6
    piece_area = piece_side * piece_side
    pieces = area / piece_area
    weight_kg = area * 8
    weight_ton = weight_kg / 1000.0
    print("半径 %.1f 里 ≈ %.1f 米" % (li, r))
    print("圆形面积 ≈ %.2f 平方米 (%.4f 平方公里)" % (area, area/1e6))
    print("草皮规格 %.1f m × %.1f m，每块 %.2f 平方米" % (piece_side, piece_side, piece_area))
    print("约需 %.0f 块" % pieces)
    print("草皮重量约 %.2f 吨" % weight_ton)
    if li >= 5:
        print("吐槽: 这面积够建个小保护区了。")
    if weight_ton > 10:
        print("吐槽: 草皮重 %.2f 吨，山路先修好吧。" % weight_ton)

def cmd_dot(args):
    if len(args) < 2:
        print("用法: dot 1,2,3 4,5,6")
        return
    a = [float(x) for x in args[0].split(',')]
    b = [float(x) for x in args[1].split(',')]
    if len(a) != len(b):
        print("向量长度不一致"); return
    print("点积 =", sum(x*y for x, y in zip(a, b)))

def cmd_guess(args):
    if not args:
        print("用法: guess <十进制数 或 0x... 或 连续hex字节，如 7f454c46>")
        return
    t = args[0].strip()
    if t.lower().startswith("0x") or t.lower().startswith("0b") or t.isdigit():
        try:
            v = int(t, 0)
        except ValueError:
            print("不是数字"); return
        print("数值:", v)
        if 32 <= v < 127:
            print("ASCII 可打印字符:", repr(chr(v)))
        elif v in (9, 10, 13):
            print("控制字符: 空白/换行/回车")
        else:
            print("不是常见可打印 ASCII。")
        return
    hx = t.replace(" ", "").replace(",", "")
    if len(hx) % 2 != 0:
        print("hex 长度不是偶数"); return
    try:
        data = bytes.fromhex(hx)
    except ValueError:
        print("不是合法 hex"); return
    print("字节数:", len(data))
    if data.startswith(b"\x7fELF"): print("猜想: ELF")
    elif data.startswith(b"\xca\xfe\xba\xbe"): print("猜想: Java class")
    elif data.startswith(b"PK\x03\x04"): print("猜想: ZIP/JAR/APK")
    elif data.startswith(b"\x89PNG"): print("猜想: PNG")
    elif data.startswith(b"%PDF"): print("猜想: PDF")
    else: print("猜不出来，像二进制数据。")

def _escape_for_c(t):
    return t.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')

def _escape_for_py(t):
    return t.replace('\\', '\\\\').replace("'", "\\'").replace('\n', '\\n')

def cmd_code(args):
    if not args:
        print("用法: code print <文本> | code binary <0/1串> | code hex <hex字节>")
        return
    sub = args[0].lower()
    if sub == "print":
        txt = " ".join(args[1:]) if len(args) > 1 else "hello"
        c_txt = _escape_for_c(txt)
        py_txt = _escape_for_py(txt)
        print("--- C ---")
        print('#include <stdio.h>\nint main(){ printf("%s\\n"); return 0; }' % c_txt)
        print("--- Python ---")
        print("print('%s')" % py_txt)
        print("--- Rust ---")
        print('fn main() { println!("%s"); }' % c_txt)
        return
    if sub in ("binary", "bin", "hex"):
        raw = "".join(args[1:]).strip()
        if sub in ("binary", "bin"):
            bits = raw.replace(" ", "")
            if not bits or any(ch not in "01" for ch in bits):
                print("二进制只允许 0/1"); return
            if len(bits) % 8 != 0:
                bits = bits.zfill((len(bits) + 7) // 8 * 8)
            data = bytes(int(bits[i:i+8], 2) for i in range(0, len(bits), 8))
        else:
            hx = raw.replace(" ", "").replace("0x", "")
            if len(hx) % 2:
                print("hex 长度不是偶数"); return
            try: data = bytes.fromhex(hx)
            except ValueError: print("不是合法 hex"); return
        print("字节数:", len(data))
        print("hex:", data.hex())
        try:
            txt = data.decode("utf-8")
            printable = sum(1 for c in txt if 32 <= ord(c) < 127 or c in "\n\r\t")
            if len(txt) > 0 and printable / len(txt) > 0.8:
                print("像文本:", repr(txt))
                print("C:    printf(\"%s\\n\");" % _escape_for_c(txt))
                print("Py:   print(%r)" % txt)
                print("Rs:   println!(\"%s\");" % _escape_for_c(txt))
            else:
                print("不像纯文本。")
        except Exception:
            print("不是 UTF-8 文本。")
        return
    print("未知子命令")

COLOR_NAMES = {
    "black": (0,0,0), "white": (255,255,255), "red": (255,0,0),
    "green": (0,128,0), "blue": (0,0,255), "yellow": (255,255,0),
    "cyan": (0,255,255), "magenta": (255,0,255), "orange": (255,165,0),
    "purple": (128,0,128), "gray": (128,128,128), "pink": (255,192,203),
    "brown": (165,42,42),
}

def _print_color(r, g, b):
    if not (0 <= r <= 255 and 0 <= g <= 255 and 0 <= b <= 255):
        print("RGB 必须在 0-255"); return
    hex_code = "#%02X%02X%02X" % (r, g, b)
    argb = (0xFF << 24) | (r << 16) | (g << 8) | b
    print("RGB: %d, %d, %d" % (r, g, b))
    print("HEX: %s" % hex_code)
    print("浮点: %.4f, %.4f, %.4f" % (r/255, g/255, b/255))
    print("ARGB8888: 0x%08X" % argb)
    print("二进制(ARGB): " + format(argb, "032b"))
    print("C: 0x%08X | CSS: %s | Rust: 0x%08X" % (argb, hex_code, argb))

def cmd_color(args):
    if not args:
        print("用法: color #RRGGBB | color r g b | color rgb r g b | color name <颜色名>")
        return
    if args[0].lower() == "name":
        if len(args) < 2:
            print("用法: color name <black|white|red|...>"); return
        nm = args[1].lower()
        if nm not in COLOR_NAMES:
            print("不认识的颜色名，可选:", ", ".join(sorted(COLOR_NAMES.keys()))); return
        _print_color(*COLOR_NAMES[nm]); return
    if args[0].lower() == "rgb":
        args = args[1:]
    if len(args) == 1 and args[0].startswith("#"):
        h = args[0][1:]
        if len(h) == 3:
            h = "".join(c*2 for c in h)
        if len(h) not in (3, 6):
            print("hex 颜色需要 3 或 6 位，如 #F80 或 #FF8800"); return
        try:
            r = int(h[0:2], 16); g = int(h[2:4], 16); b = int(h[4:6], 16)
        except ValueError:
            print("不是合法 hex 颜色"); return
        _print_color(r, g, b); return
    if len(args) == 3:
        try:
            r, g, b = int(args[0]), int(args[1]), int(args[2])
        except ValueError:
            print("RGB 要是整数"); return
        _print_color(r, g, b); return
    print("用法: color #RRGGBB | color r g b | color rgb r g b | color name <颜色名>")

def _have_cmd(name):
    return shutil.which(name) is not None

def cmd_probe(args):
    if not args:
        print("用法: probe <lang> <text>  或 probe bin <hexbytes>")
        return
    lang = args[0].lower()
    rest = args[1:]
    if lang == "bin":
        hx = "".join(rest).replace("0x", "").replace(" ", "")
        if len(hx) % 2:
            print("hex 长度不是偶数"); return
        try: data = bytes.fromhex(hx)
        except ValueError: print("不是合法 hex"); return
        print("字节数:", len(data))
        print("hex:", data.hex())
        if data.startswith(b"\x7fELF"):
            print("这是 ELF。")
        else:
            print("不是 ELF，或者只有片段。")
        return
    text = " ".join(rest) if rest else "hello"
    if lang == "c":
        if not _have_cmd("gcc"):
            print("本机没有 gcc，试试 probe python 或 probe bin"); return
        code = '#include <stdio.h>\nint main(){ printf("%s\\n"); return 0; }\n' % text.replace('"', '\\"')
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "t.c"); exe = os.path.join(td, "t.out")
            open(src, "w", encoding="utf-8").write(code)
            try:
                subprocess.check_call(["gcc", src, "-o", exe], timeout=10)
                print("C 编译成功，大小:", os.path.getsize(exe))
                print("前16字节 hex:", open(exe, "rb").read(16).hex())
            except Exception as e:
                print("C 编译失败:", e)
        return
    if lang == "rust":
        if not _have_cmd("rustc"):
            print("本机没有 rustc，试试 probe c 或 probe python"); return
        code = 'fn main() { println!("%s"); }\n' % text.replace('"', '\\"')
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "t.rs"); exe = os.path.join(td, "t.out")
            open(src, "w", encoding="utf-8").write(code)
            try:
                subprocess.check_call(["rustc", src, "-o", exe], timeout=20)
                print("Rust 编译成功，大小:", os.path.getsize(exe))
                print("前16字节 hex:", open(exe, "rb").read(16).hex())
            except Exception as e:
                print("Rust 编译失败:", e)
        return
    if lang == "python":
        if not _have_cmd("python3"):
            print("本机没有 python3"); return
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "t.py")
            open(src, "w", encoding="utf-8").write('print("%s")\n' % text.replace('"', '\\"'))
            try:
                subprocess.check_call(["python3", "-m", "py_compile", src], timeout=5)
                pyc = None
                for root, _, files in os.walk(td):
                    for fn in files:
                        if fn.endswith(".pyc"):
                            pyc = os.path.join(root, fn)
                if pyc:
                    data = open(pyc, "rb").read(16)
                    print("pyc 前16字节 hex:", data.hex())
                    print("pyc 魔数:", data[:4].hex())
                else:
                    print("没找到 pyc")
            except Exception as e:
                print("python 失败:", e)
        return
    if lang == "asm":
        if not _have_cmd("nasm"):
            print("本机没有 nasm"); return
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "t.asm"); obj = os.path.join(td, "t.o")
            open(src, "w").write("section .text\nglobal _start\n_start:\n    mov eax, 1\n    int 0x80\n")
            try:
                subprocess.check_call(["nasm", "-f", "elf64", src, "-o", obj], timeout=5)
                print("asm 目标前16字节:", open(obj, "rb").read(16).hex())
            except Exception as e:
                print("nasm 失败:", e)
        return
    print("未知语言，试试 c / rust / python / asm / bin")

def run_one(line):
    parts = line.split()
    if not parts:
        return
    cmd = parts[0].lower()
    if cmd in ("q", "quit", "exit"):
        return
    if cmd == "bench":
        run_bench(); return
    if cmd == "help":
        cmd_help(); return
    if cmd == "sci":
        cmd_sci(parts[1:]); return
    if cmd == "cs":
        cmd_cs(parts[1:]); return
    if cmd == "ai":
        cmd_ai(parts[1:]); return
    if cmd == "land":
        cmd_land(parts[1:]); return
    if cmd == "dot":
        cmd_dot(parts[1:]); return
    if cmd == "guess":
        cmd_guess(parts[1:]); return
    if cmd == "code":
        cmd_code(parts[1:]); return
    if cmd == "color":
        cmd_color(parts[1:]); return
    if cmd == "probe":
        cmd_probe(parts[1:]); return
    if cmd == "mem":
        cmd_mem(parts[1:]); return
    if cmd == "about":
        cmd_about(parts[1:]); return
    try:
        v = Parser(line).parse()
        print(format_result(v))
    except Exception as e:
        print("err:", e)



def run_tasks_line(line):
    if ";" in line:
        tasks = [t.strip() for t in line.split(";") if t.strip()]
        for idx, t in enumerate(tasks):
            if t.lower() in ("q", "quit", "exit"):
                return
            print("[%d] %s" % (idx + 1, t))
            run_one(t)
            if idx != len(tasks) - 1:
                print("---")
    else:
        run_one(line)

def run_script_mode(args):
    # 支持 -c "cmd1; cmd2" 和 --pipe (从 stdin 读行)
    import sys
    i = 0
    stdin_mode = False
    while i < len(args):
        a = args[i]
        if a in ("-c", "--cmd"):
            if i + 1 >= len(args):
                print("用法: -c \"命令; 命令\"")
                return 1
            run_tasks_line(args[i + 1])
            i += 2
            continue
        if a == "--pipe":
            stdin_mode = True
            i += 1
            continue
        print("未知参数:", a)
        return 2
    if stdin_mode:
        for line in sys.stdin:
            line = line.strip()
            if not line: continue
            if line.lower() in ("q", "quit", "exit"): break
            run_one(line)
    return 0




def cmd_mem(args):
    if not args:
        print("用法: mem <value+unit>，如 4KB 2MB 1GiB；或 mem fb 1920 1080 [bpp]")
        return
    if args[0].lower() == "fb":
        if len(args) < 3:
            print("用法: mem fb <width> <height> [bpp=32]")
            return
        w = int(args[1]); h = int(args[2])
        bpp = int(args[3]) if len(args) > 3 else 32
        bytes_per_px = bpp // 8
        total = w * h * bytes_per_px
        print("分辨率: %dx%d, 每像素 %d bit (%d 字节)" % (w, h, bpp, bytes_per_px))
        print("总字节: %d" % total)
        print("约 %.2f KiB / %.2f MiB / %.6f GiB" % (total/1024, total/1024/1024, total/1024/1024/1024))
        print("4KB 页数: %d" % ((total + 4095) // 4096))
        return

    tok = args[0].strip()
    units = {"b":1, "kb":1024, "kib":1024, "mb":1024**2, "mib":1024**2,
             "gb":1024**3, "gib":1024**3, "tb":1024**4, "tib":1024**4}
    low = tok.lower()
    mult = 1
    num = tok
    for u in sorted(units.keys(), key=len, reverse=True):
        if low.endswith(u):
            num = tok[:-len(u)]
            mult = units[u]
            break
    try:
        v = float(num)
    except ValueError:
        print("看不懂，比如 4KB、2MB、1GiB")
        return
    total = v * mult
    print("输入: %s = %.0f 字节" % (tok, total))
    print("B: %.0f" % total)
    print("KB(KiB): %.4f" % (total/1024))
    print("MB(MiB): %.6f" % (total/1024/1024))
    print("GB(GiB): %.9f" % (total/1024/1024/1024))
    print("4KB 页数: %d" % ((total + 4095) // 4096))




def cmd_about(args):
    print("TermNum v0.4")
    print("C (libnumcore.so) + Rust (libtermnum_fmt.so) + Python (termnum.py)")
    print("支持：表达式/括号/大数、; 批量、-c 直跑、--pipe、sci/cs/ai/land/dot/guess/code/color/probe/mem/bench")
    print("说明：教学用原型；probe 会调用本机编译器；终端输出预设，不是完整逆向。")


def main():
    import sys
    if len(sys.argv) > 1:
        sys.exit(run_script_mode(sys.argv[1:]))
        return
    print("TermNum = C(小整数运算) + Rust(格式化) + Python(解析大数/表达式)")
    if not has_rs:
        print("提示：没找到 libtermnum_fmt.so，格式先用 Python 回退")
    print("输入 help 看命令，分号 ; 可以批量；也支持 -c \"cmd\" 和 --pipe；q 退出")
    while True:
        try:
            line = input("> ").strip()
        except EOFError:
            break
        if not line:
            continue
        if line in ("q", "quit", "exit"):
            break
        if ";" in line:
            tasks = [t.strip() for t in line.split(";") if t.strip()]
            for idx, t in enumerate(tasks):
                if t.lower() in ("q", "quit", "exit"):
                    return
                print("[%d] %s" % (idx + 1, t))
                run_one(t)
                if idx != len(tasks) - 1:
                    print("---")
        else:
            run_one(line)

if __name__ == "__main__":
    main()
