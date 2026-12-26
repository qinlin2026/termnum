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


VARS = {"ans": 0}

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
        if c.isalpha() or c == '_':
            start = self.i
            while self.i < self.n and (self.s[self.i].isalnum() or self.s[self.i] == '_'):
                self.i += 1
            return ("VAR", self.s[start:self.i])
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
        if self.cur[0] == "VAR":
            name = self.eat("VAR")
            if name not in VARS:
                raise ValueError("unknown var: " + name)
            return VARS[name]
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

JSON_MODE = False

def format_result(v):
    if JSON_MODE:
        return "{\"value\": %d, \"hex\": \"%s\"}" % (v, hex(v))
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
  char <v>             字符/十进制/hex/bin/octal 互转
  unit <v> <from> <to> 长度/重量/存储单位换算
  变量: x = 10 然后 x*2，ans 是上次结果
  time now | diff | add    日期/时间
  pct <a> <b> | of | change 百分比
  fin interest|loan        利率/贷款
  stat 1,2,3               统计
  base <v> <2|8|10|16|36>  进制转换
  factor <n>               质因数分解
  rand <min> <max>         随机数
  history                  最近历史
  file <path>              从文件读命令/表达式并批量执行
  csv <path> [col]         分析 CSV 某列数字和趋势
  img <path>               识别 PNG/JPEG/BMP/GIF 尺寸和大小
  macro define/run/list    宏
  grep <正则> <file>       正则搜索
  matrix mul/det/T         矩阵
  bitfield <v> <s> <w>     取位段
  plot <csv> <col>         终端 ASCII 折线
  alias <name> <cmd>       别名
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
    parts = [x.strip("'\"") if (len(x) >= 2 and x[0] == x[-1] and x[0] in "'\"") else x for x in parts]
    cmd = parts[0].lower()
    if cmd in ALIASES and cmd not in ("alias", "macro"):
        for t in split_tasks(ALIASES[cmd]):
            if t:
                run_one(t)
        return
    # 历史在真正计算/赋值时记录，避免重复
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
    if cmd == "char":
        cmd_char(parts[1:]); return
    if cmd == "unit":
        cmd_unit(parts[1:]); return
    if cmd == "time":
        cmd_time(parts[1:]); return
    if cmd == "pct":
        cmd_pct(parts[1:]); return
    if cmd == "fin":
        cmd_fin(parts[1:]); return
    if cmd == "stat":
        cmd_stat(parts[1:]); return
    if cmd == "base":
        cmd_base(parts[1:]); return
    if cmd == "factor":
        cmd_factor(parts[1:]); return
    if cmd == "rand":
        cmd_rand(parts[1:]); return
    if cmd == "history":
        cmd_history(parts[1:]); return
    if cmd == "file":
        cmd_file(parts[1:]); return
    if cmd == "csv":
        cmd_csv(parts[1:]); return
    if cmd == "img":
        cmd_img(parts[1:]); return
    if cmd == "macro":
        cmd_macro(parts[1:]); return
    if cmd == "grep":
        cmd_grep(parts[1:]); return
    if cmd == "matrix":
        cmd_matrix(parts[1:]); return
    if cmd == "bitfield":
        cmd_bitfield(parts[1:]); return
    if cmd == "plot":
        cmd_plot(parts[1:]); return
    if cmd == "alias":
        cmd_alias(parts[1:]); return
    try:
        if "=" in line and not any(op in line for op in ("==", "!=", "<=", ">=")):
            left, right = line.split("=", 1)
            name = left.strip()
            if not name or not (name[0].isalpha() or name[0] == '_'):
                raise ValueError("bad var name")
            v = Parser(right.strip()).parse()
            VARS[name] = v
            VARS["ans"] = v
            HISTORY.append(name + " = " + str(v))
            print(name, "=", format_result(v))
            return
        v = Parser(line).parse()
        VARS["ans"] = v
        HISTORY.append(line + " => " + str(v))
        print(format_result(v))
    except Exception as e:
        print("err: 输入有问题 ->", e)





def split_tasks(line):
    tasks = []
    buf = []
    in_s = False
    in_d = False
    for ch in line:
        if ch == "'" and not in_d:
            in_s = not in_s
            buf.append(ch)
        elif ch == '"' and not in_s:
            in_d = not in_d
            buf.append(ch)
        elif ch == ';' and not in_s and not in_d:
            t = ''.join(buf).strip()
            if t: tasks.append(t)
            buf = []
        else:
            buf.append(ch)
    t = ''.join(buf).strip()
    if t: tasks.append(t)
    return tasks


def run_tasks_line(line):
    if ";" in line:
        tasks = split_tasks(line)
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
        if a == "--json":
            global JSON_MODE
            JSON_MODE = True
            i += 1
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




def cmd_char(args):
    if not args:
        print("用法: char <字符|十进制|0x..|0b..|八进制>")
        return
    t = args[0].strip()
    if len(t) == 1 and not t.isdigit():
        v = ord(t)
        print("字符:", repr(t))
        print("十进制:", v)
        print("hex: 0x%X" % v)
        print("bin:", bin(v)[2:])
        print("octal: 0o%o" % v)
        return
    try:
        if t.lower().startswith("0x"):
            v = int(t, 16)
        elif t.lower().startswith("0b"):
            v = int(t, 2)
        elif t.lower().startswith("0o"):
            v = int(t, 8)
        else:
            v = int(t, 10)
    except ValueError:
        print("看不懂，比如 char A、char 65、char 0x41")
        return
    print("数值:", v)
    print("hex: 0x%X" % v)
    print("bin:", bin(v)[2:])
    print("octal: 0o%o" % v)
    print("ASCII/Unicode:", chr(v) if 0 <= v <= 0x10FFFF else "(不可打印)")




def cmd_unit(args):
    if len(args) < 3:
        print("用法: unit <数值> <from> <to>，如 unit 10 km m / unit 1.5 GB MB / unit 10 jin kg")
        return
    try:
        v = float(args[0])
    except ValueError:
        print("数值不对"); return
    a = args[1].lower(); b = args[2].lower()

    length = {"m":1, "km":1000, "cm":0.01, "mm":0.001, "mi":1609.344, "ft":0.3048, "in":0.0254, "li":500}
    weight = {"kg":1, "g":0.001, "mg":0.000001, "t":1000, "lb":0.45359237, "oz":0.0283495, "jin":0.5}
    storage = {"b":1, "kb":1024, "mb":1024**2, "gb":1024**3, "tb":1024**4}

    if a in length and b in length:
        print("%g %s = %g %s" % (v, a, v * length[a] / length[b], b)); return
    if a in weight and b in weight:
        print("%g %s = %g %s" % (v, a, v * weight[a] / weight[b], b)); return
    if a in storage and b in storage:
        print("%g %s = %g %s" % (v, a, v * storage[a] / storage[b], b)); return
    print("不支持的单位组合，或单位不在同一类（长度/重量/存储）")




import datetime
import random

HISTORY = []

def cmd_time(args):
    if not args:
        print("用法: time now | time diff <YYYY-MM-DD> <YYYY-MM-DD> | time add <YYYY-MM-DD> <days>")
        return
    sub = args[0].lower()
    if sub == "now":
        now = datetime.datetime.now()
        print("now:", now.strftime("%Y-%m-%d %H:%M:%S"))
        print("unix:", int(now.timestamp()))
        return
    if sub == "diff" and len(args) >= 3:
        try:
            d1 = datetime.datetime.strptime(args[1], "%Y-%m-%d")
            d2 = datetime.datetime.strptime(args[2], "%Y-%m-%d")
        except ValueError:
            print("日期格式 YYYY-MM-DD"); return
        days = (d2 - d1).days
        print("相差 %d 天 (%.2f 周)" % (days, days/7))
        return
    if sub == "add" and len(args) >= 3:
        try:
            d1 = datetime.datetime.strptime(args[1], "%Y-%m-%d")
            n = int(args[2])
        except ValueError:
            print("用法: time add YYYY-MM-DD days"); return
        print((d1 + datetime.timedelta(days=n)).strftime("%Y-%m-%d"))
        return
    print("用法: time now | time diff <d1> <d2> | time add <d> <days>")

def cmd_pct(args):
    if len(args) < 2:
        print("用法: pct <a> <b>  (a 是 b 的百分之几) | pct of <b> <p> | pct change <old> <new>")
        return
    if args[0].lower() == "of":
        if len(args) < 3:
            print("用法: pct of <b> <p>"); return
        b = float(args[1]); p = float(args[2])
        print("%g 的 %g%% = %g" % (b, p, b * p / 100)); return
    if args[0].lower() == "change":
        if len(args) < 3:
            print("用法: pct change <old> <new>"); return
        old = float(args[1]); new = float(args[2])
        if old == 0:
            print("old 为 0 无法算变化率"); return
        print("变化: %+.4f%%" % ((new - old) / old * 100)); return
    a = float(args[0]); b = float(args[1])
    if b == 0:
        print("分母不能为 0"); return
    print("%g 是 %g 的 %.4f%%" % (a, b, a / b * 100))

def cmd_fin(args):
    if len(args) < 2:
        print("用法: fin interest <本金> <年利率%> <年数> | fin loan <本金> <年利率%> <年数>")
        return
    sub = args[0].lower()
    if sub == "interest" and len(args) >= 4:
        p = float(args[1]); r = float(args[2]) / 100; t = float(args[3])
        simple = p * (1 + r * t)
        compound = p * ((1 + r) ** t)
        print("单利总额: %.2f" % simple)
        print("复利总额: %.2f" % compound)
        print("复利利息: %.2f" % (compound - p))
        return
    if sub == "loan" and len(args) >= 4:
        p = float(args[1]); r = float(args[2]) / 100 / 12; n = float(args[3]) * 12
        if r == 0:
            print("月供: %.2f" % (p / n)); return
        m = p * r * (1 + r) ** n / ((1 + r) ** n - 1)
        print("月供: %.2f" % m)
        print("总还款: %.2f, 总利息: %.2f" % (m * n, m * n - p))
        return
    print("用法: fin interest <p> <r%> <years> | fin loan <p> <r%> <years>")

def cmd_stat(args):
    if not args:
        print("用法: stat 1,2,3,4")
        return
    try:
        xs = [float(x) for x in args[0].split(',')]
    except ValueError:
        print("输入数字用逗号分隔"); return
    n = len(xs)
    mean = sum(xs) / n
    var = sum((x - mean) ** 2 for x in xs) / n
    xs_sorted = sorted(xs)
    if n % 2:
        median = xs_sorted[n // 2]
    else:
        median = (xs_sorted[n//2 - 1] + xs_sorted[n//2]) / 2
    print("n=%d 均值=%.4f 中位数=%.4f 方差=%.4f 标准差=%.4f 最小=%.4f 最大=%.4f" %
          (n, mean, median, var, var ** 0.5, min(xs), max(xs)))

def cmd_base(args):
    if len(args) < 2:
        print("用法: base <val> <to_base>，to_base 为 2/8/10/16/36")
        return
    try:
        v = int(args[0], 0)
    except ValueError:
        print("数值不支持"); return
    b = int(args[1])
    if b < 2 or b > 36:
        print("进制范围 2-36"); return
    digits = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    if v == 0:
        print("0"); return
    neg = v < 0
    v = abs(v)
    out = []
    while v:
        out.append(digits[v % b])
        v //= b
    res = ''.join(reversed(out))
    if neg: res = '-' + res
    print("%d 转 %d 进制 = %s" % (int(args[0], 0), b, res))

def cmd_factor(args):
    if not args:
        print("用法: factor <正整数>")
        return
    try:
        n = int(args[0])
    except ValueError:
        print("要整数"); return
    if n < 2:
        print("要 >=2"); return
    x = n
    factors = []
    d = 2
    while d * d <= x:
        while x % d == 0:
            factors.append(d)
            x //= d
        d += 1
    if x > 1:
        factors.append(x)
    print("%d = %s" % (n, " * ".join(str(f) for f in factors)))

def cmd_rand(args):
    if len(args) < 2:
        print("用法: rand <min> <max>")
        return
    a = int(args[0]); b = int(args[1])
    if a > b:
        a, b = b, a
    print("随机: %d" % random.randint(a, b))

def cmd_history(args):
    if not HISTORY:
        print("还没有历史记录")
        return
    for i, h in enumerate(HISTORY[-20:], 1):
        print("%d: %s" % (i, h))




import struct

def cmd_file(args):
    if not args:
        print("用法: file <路径>，一行一条命令/表达式，# 注释跳过")
        return
    path = " ".join(args)
    if not os.path.exists(path):
        print("文件不存在:", path); return
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except Exception as e:
        print("读取失败:", e); return
    count = 0
    for line in lines:
        t = line.strip()
        if not t or t.startswith("#"):
            continue
        print(">>", t)
        run_one(t)
        count += 1
    print("共处理 %d 行" % count)

def _parse_csv_simple(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    rows = []
    for ln in lines:
        if not ln.strip(): continue
        rows.append([c.strip() for c in ln.split(",")])
    return rows

def cmd_csv(args):
    if not args:
        print("用法: csv <路径> [列号从0开始]")
        return
    path = args[0]
    if not os.path.exists(path):
        print("文件不存在:", path); return
    rows = _parse_csv_simple(path)
    if not rows:
        print("空文件"); return
    col = int(args[1]) if len(args) > 1 else 0
    vals = []
    for r in rows:
        if col < len(r):
            try:
                vals.append(float(r[col]))
            except ValueError:
                pass
    if not vals:
        print("这一列没有可解析的数字"); return
    n = len(vals)
    mean = sum(vals)/n
    var = sum((x-mean)**2 for x in vals)/n
    sv = sorted(vals)
    median = sv[n//2] if n % 2 else (sv[n//2-1] + sv[n//2]) / 2
    print("行数:", len(rows), "列:", col, "有效数字:", n)
    print("最小=%.4f 最大=%.4f 均值=%.4f 中位=%.4f 标准差=%.4f" %
          (min(vals), max(vals), mean, median, var ** 0.5))
    # 简单趋势：前后半段均值对比
    half = n // 2
    if half >= 1:
        a = sum(vals[:half])/half
        b = sum(vals[half:])/(n-half)
        trend = "上升" if b > a else ("下降" if b < a else "平稳")
        print("趋势(前半均值 %.4f -> 后半均值 %.4f): %s" % (a, b, trend))

def cmd_img(args):
    if not args:
        print("用法: img <路径>，识别 PNG/JPEG/BMP/GIF 基本信息")
        return
    path = " ".join(args)
    if not os.path.exists(path):
        print("文件不存在:", path); return
    data = open(path, "rb").read(1024 * 1024)
    size = os.path.getsize(path)
    w = h = None
    kind = "unknown"
    if data.startswith(b"\x89PNG\r\n\x1a\n") and len(data) >= 24:
        kind = "PNG"
        w, h = struct.unpack(">II", data[16:24])
    elif data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        kind = "GIF"
        w = int.from_bytes(data[6:8], "little")
        h = int.from_bytes(data[8:10], "little")
    elif data.startswith(b"BM"):
        kind = "BMP"
        w = int.from_bytes(data[18:22], "little")
        h = int.from_bytes(data[22:26], "little")
    elif data.startswith(b"\xff\xd8"):
        kind = "JPEG"
        # 简单扫 SOF0/SOF2 找宽高
        i = 2
        while i + 8 < len(data):
            if data[i] != 0xFF:
                i += 1; continue
            marker = data[i+1]
            if marker in (0xC0, 0xC2):
                h = int.from_bytes(data[i+3:i+5], "big")
                w = int.from_bytes(data[i+5:i+7], "big")
                break
            if marker in (0xD8, 0xD9):
                i += 2; continue
            if i + 4 >= len(data): break
            seglen = int.from_bytes(data[i+2:i+4], "big")
            i += 2 + seglen
    print("格式:", kind)
    print("大小: %d 字节 (%.2f KB)" % (size, size / 1024))
    if w and h:
        print("尺寸: %dx%d" % (w, h))
        print("像素数: %d" % (w * h))
        print("RGBA8888 约占用: %.2f MB" % (w * h * 4 / 1024 / 1024))
    else:
        print("没解析出尺寸（可能是 JPEG 复杂头或片段不够）")




import re

ALIASES = {}
LAST_JSON = None

def cmd_macro(args):
    if not args:
        print("用法: macro define <名字> <命令;命令> | macro run <名字> | macro list")
        return
    sub = args[0].lower()
    if sub == "define":
        if len(args) < 3:
            print("用法: macro define <名字> <命令;命令>")
            return
        name = args[1]
        body = " ".join(args[2:]).strip()
        if len(body) >= 2 and body[0] == body[-1] and body[0] in "'\"":
            body = body[1:-1]
        ALIASES[name] = body
        print("宏已保存:", name, "=", body)
        return
    if sub == "run":
        if len(args) < 2:
            print("用法: macro run <名字>")
            return
        name = args[1]
        if name not in ALIASES:
            print("没有这个宏:", name); return
        for t in split_tasks(ALIASES[name]):
            t = t.strip()
            if t:
                print(">>", t)
                run_one(t)
        return
    if sub == "list":
        if not ALIASES:
            print("还没有宏")
        for k, v in ALIASES.items():
            print(k, "=", v)
        return
    print("用法: macro define <名字> <命令;命令> | macro run <名字> | macro list")

def cmd_grep(args):
    if len(args) < 2:
        print("用法: grep <正则> <文件路径>")
        return
    pat = args[0]
    path = " ".join(args[1:])
    if not os.path.exists(path):
        print("文件不存在:", path); return
    try:
        rx = re.compile(pat)
    except re.error as e:
        print("正则不合法:", e); return
    lines = open(path, encoding="utf-8", errors="ignore").read().splitlines()
    hits = 0
    for i, ln in enumerate(lines, 1):
        if rx.search(ln):
            print("%d: %s" % (i, ln))
            hits += 1
    print("命中 %d 行" % hits)

def cmd_matrix(args):
    if not args:
        print("用法: matrix mul '1,2;3,4' '5,6;7,8' | matrix det '1,2;3,4' | matrix T '1,2;3,4'")
        return
    sub = args[0].lower()
    def parse_mat(txt):
        rows = []
        for part in txt.split(";"):
            part = part.strip()
            if not part: continue
            rows.append([float(x) for x in part.split(",")])
        return rows
    if sub == "mul" and len(args) >= 3:
        A = parse_mat(args[1]); B = parse_mat(args[2])
        if len(A[0]) != len(B):
            print("维度不匹配"); return
        C = [[sum(A[i][k] * B[k][j] for k in range(len(B))) for j in range(len(B[0]))] for i in range(len(A))]
        for row in C:
            print(" ".join("%g" % x for x in row))
        return
    if sub == "det" and len(args) >= 2:
        A = parse_mat(args[1])
        n = len(A)
        if any(len(r) != n for r in A):
            print("需要方阵"); return
        det = 1.0
        M = [r[:] for r in A]
        for i in range(n):
            piv = max(range(i, n), key=lambda r: abs(M[r][i]))
            if abs(M[piv][i]) < 1e-12:
                print("det = 0"); return
            if piv != i:
                M[i], M[piv] = M[piv], M[i]
                det = -det
            det *= M[i][i]
            for r in range(i+1, n):
                f = M[r][i] / M[i][i]
                for c in range(i, n):
                    M[r][c] -= f * M[i][c]
        print("det = %g" % det)
        return
    if sub == "t" and len(args) >= 2:
        A = parse_mat(args[1])
        T = [[A[r][c] for r in range(len(A))] for c in range(len(A[0]))]
        for row in T:
            print(" ".join("%g" % x for x in row))
        return
    print("用法: matrix mul/det/T ...")

def cmd_bitfield(args):
    if len(args) < 3:
        print("用法: bitfield <value> <start> <width>  (取某段位并显示)")
        return
    try:
        v = int(args[0], 0); start = int(args[1]); width = int(args[2])
    except ValueError:
        print("参数要整数"); return
    if width <= 0 or width > 64:
        print("width 1-64"); return
    mask = (1 << width) - 1
    seg = (v >> start) & mask
    print("原值: 0x%X (%d)" % (v, v))
    print("位[%d:%d] = 0x%X (%d)" % (start + width - 1, start, seg, seg))
    print("二进制段: %s" % format(seg, "0%db" % width))

def cmd_plot(args):
    if len(args) < 2:
        print("用法: plot <文件.csv> <列号>")
        return
    path = args[0]
    col = int(args[1]) if len(args) > 1 else 0
    if not os.path.exists(path):
        print("文件不存在:", path); return
    rows = _parse_csv_simple(path)
    vals = []
    for r in rows:
        if col < len(r):
            try:
                vals.append(float(r[col]))
            except ValueError:
                pass
    if not vals:
        print("没有数字"); return
    mn, mx = min(vals), max(vals)
    height = 8
    width = min(len(vals), 60)
    # 采样到 width
    step = max(1, len(vals) // width)
    sampled = vals[::step][:width]
    for level in range(height, 0, -1):
        line = ""
        for v in sampled:
            if mx == mn:
                pos = 1
            else:
                pos = int((v - mn) / (mx - mn) * (height - 1)) + 1
            line += "█" if pos >= level else " "
        print(line)
    print("最低 %.4f，最高 %.4f，点数 %d" % (mn, mx, len(vals)))
    print("值: " + " ".join("%.1f" % v for v in sampled[:20]))

def cmd_alias(args):
    if not args:
        print("用法: alias <名字> <命令> | alias list")
        return
    if args[0].lower() == "list":
        if not ALIASES:
            print("还没有别名")
        for k, v in ALIASES.items():
            print(k, "=", v)
        return
    if len(args) < 2:
        print("用法: alias <名字> <命令>")
        return
    body = " ".join(args[1:]).strip()
    if len(body) >= 2 and body[0] == body[-1] and body[0] in "'\"":
        body = body[1:-1]
    ALIASES[args[0]] = body
    print("别名已保存:", args[0], "->", ALIASES[args[0]])


def main():
    import sys
    if len(sys.argv) > 1:
        a0 = sys.argv[1]
        if a0 in ("--version", "-V"):
            print("TermNum v0.4")
            return
        if a0 in ("-h", "--help"):
            cmd_help()
            return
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
            tasks = split_tasks(line)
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
