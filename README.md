# TermNum

**English:**  
TermNum is a tiny terminal tool for people learning how computers store and show text and numbers. You give it a character, a decimal number, or a hex value, and it shows you what that thing looks like in decimal, hexadecimal, binary, and bytes. It is not a compiler, not an emulator — just a fast little lookup/explainer for the stuff beginners get confused by.

**中文：**  
TermNum 是一个给初学计算机的人用的小终端工具。你输入一个字符、十进制数字或者十六进制值，它会告诉你在十进制、十六进制、二进制和字节里分别长什么样。它不是编译器，也不是模拟器，就是一个查得快、讲得明白的小工具，专门解决初学者常搞混的编码和进制问题。

---

## Why this matters / 为什么重要

**English:**  
When you start learning C, assembly, CPU design, or operating systems, you hit questions like: why is `'A'` equal to 65? what does `0x41` mean? why is `0b01000001` the same thing? what is a UTF-8 byte? These are not hard, but they are everywhere, and if you don't have a quick way to check them, you waste time and lose confidence. TermNum exists to make that painless.

**中文：**  
学 C 语言、汇编、CPU 设计或者操作系统的时候，你会不停碰到这种问题：为什么 `'A'` 是 65？`0x41` 是什么？为什么 `0b01000001` 是同一个东西？UTF-8 字节又是什么？这些都不难，但到处都是；如果没有一个顺手的工具去查，就会浪费时间、越学越虚。TermNum 就是为了让这件事不烦人。

---

## What it does / 它干什么

**English:**  
- Input a character: show decimal, hex, binary, UTF-8 bytes.  
- Input a decimal number: show hex and binary.  
- Input a hex number: show decimal and binary.  
- Keep output short and readable, so a beginner can actually read it.

**中文：**  
- 输入字符：显示十进制、十六进制、二进制和 UTF-8 字节。  
- 输入十进制数：显示十六进制和二进制。  
- 输入十六进制数：显示十进制和二进制。  
- 输出尽量短、能看懂，不让初学者一上来就被一大坨信息砸晕。

---

## How to run / 怎么运行

**English:**  
```bash
python main.py "A"
python main.py 65
python main.py 0x41
python main.py "A"
python main.py 65
python main.py 0x41
Project status / 项目状态

English:
Early version. It works on simple ASCII and integer cases. Some edge cases (empty input, non-ASCII, very long input, invalid hex) are not fully handled yet — that is part of why it is being built step by step.

中文：
早期版本。简单 ASCII 和整数情况已经能跑。一些边界情况（空输入、非 ASCII、超长输入、非法十六进制）还没完全处理 —— 这也是它要一步步做的原因。
A note / 一句实话

English:
This is a learning tool made by someone learning systems, not a professional product. It is meant to be simple, readable, and easy to modify.

中文：
这是一个在学系统的人做的学习工具，不是专业产品。它就该简单、好读、好改。
