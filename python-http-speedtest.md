# Python HTTP libreary speedtest

This branch investigates performance of various HTTP libraries in Python. All test scripts talk to the dCache API, and perform a recursive directory listing of a tree with ~13k objects.

## Requisites

    python3 -m venv venv
    source venv/bin/activate
    pip install aiohttp
    pip install certifi
    pip install httpx
    pip install pycurl
    pip install requests

I ran each test-*.py script several times and picked what seemed the most representative measurement.


## Result overview

| HTTP lib                |    Time | Dir entries per second | Remark |
|-------------------------|--------:|-----------------------:|--------|
| aiohttp                 |   51,84 |   251 |
| http.client             | 1:42,84 |   126 |
| http.client reuse conn  |   51,51 |   252 |
| httpx                   |   51,93 |   250 |
| httpx async             |    3,87 |  3369 | Asynchronous; increases load on API
| pycurl                  | 1:28,31 |   147 |
| requests                |   57,95 |   224 |

### ASCII art graph

| HTTP lib              | Dir entries per second |
|-----------------------|------------------------|
| aiohttp               | ███ 251                |
| http.client           | █ 126                  |
| http.client reuse     | ███ 252                |
| httpx                 | ███ 250                |
| httpx async           | ████████████████████████████████████████ 3369 |
| pycurl                | ██ 147                 |
| requests              | ███ 224                |


## aiohttp

```
(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time python3 test-aiohttp.py | wc -l
   13027
python3 test-aiohttp.py  1,29s user 0,34s system 3% cpu 51,838 total
wc -l  0,00s user 0,01s system 0% cpu 51,839 total
```

## http.client

```
(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time python3 test-http.client.py | wc -l 
   13027
python3 test-http.client.py  12,08s user 1,57s system 13% cpu 1:42,84 total
wc -l  0,01s user 0,01s system 0% cpu 1:42,84 total
```

## http.client reusing connection

```
(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time python3 test-http.client-reuse-conn.py | wc -l
   13027
python3 test-http.client-reuse-conn.py  0,88s user 0,30s system 2% cpu 51,516 total
wc -l  0,00s user 0,01s system 0% cpu 51,514 total
```

## httpx

```
(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time python3 test-httpx.py | wc -l                 
   13027
python3 test-httpx.py  1,97s user 0,46s system 4% cpu 51,935 total
wc -l  0,00s user 0,00s system 0% cpu 51,934 total
```

## httpx asynchronous

```
(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time python3 test-httpx-async.py | wc -l 
   13027
python3 test-httpx-async.py  1,10s user 0,19s system 33% cpu 3,868 total
wc -l  0,01s user 0,01s system 0% cpu 3,866 total
```

## pycurl

```
(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time python3 test-pycurl.py | wc -l
   13027
python3 test-pycurl.py  9,74s user 2,31s system 13% cpu 1:28,31 total
wc -l  0,01s user 0,01s system 0% cpu 1:28,31 total
```

## requests

```
(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time python3 test-requests.py | wc -l
   13027
python3 test-requests.py  2,49s user 0,50s system 5% cpu 57,948 total
wc -l  0,00s user 0,01s system 0% cpu 57,948 total
```
