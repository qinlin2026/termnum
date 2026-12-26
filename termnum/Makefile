CC=gcc
CFLAGS=-O2 -fPIC -Wall

all: libnumcore.so

libnumcore.so: numcore.c numcore.h
	$(CC) $(CFLAGS) -shared -o libnumcore.so numcore.c

clean:
	rm -f libnumcore.so
