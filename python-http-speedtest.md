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
| aiohttp async 10        |    4,53 |  2875 | Concurrency 10; increases load on dCache
| http.client             | 1:42,84 |   126 |
| http.client reuse conn  |   51,51 |   252 |
| httpx                   |   51,93 |   250 |
| httpx async 10          |    3,87 |  3369 | Asynchronous; increases load on dCache
| pycurl                  | 1:28,31 |   147 |
| pycurl resuse conn      | 1:04,77 |   201 |
| requests                |   57,95 |   224 |

### ASCII art graph

| HTTP lib              | Dir entries per second |
|-----------------------|------------------------|
| aiohttp               | ███ 251                |
| aiohttp async 10      | ██████████████████████████████████ 2875 |
| http.client           | █ 126                  |
| http.client reuse     | ███ 252                |
| httpx                 | ███ 250                |
| httpx async 10        | ████████████████████████████████████████ 3369 |
| pycurl                | ██ 147                 |
| pycurl reuse conn     | ██ 201                 |
| requests              | ███ 224                |

## aiohttp

```
(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time python3 test-aiohttp.py | wc -l
   13027
python3 test-aiohttp.py  1,29s user 0,34s system 3% cpu 51,838 total
wc -l  0,00s user 0,01s system 0% cpu 51,839 total
```

## aiohttp parallel

Concurrency 10.

```
(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time python3 test-aiohttp-parallel.py 10 | wc -l
   13027
python3 test-aiohttp-parallel.py 10  0,78s user 0,24s system 22% cpu 4,532 total
wc -l  0,01s user 0,01s system 0% cpu 4,531 total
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

## Asynchronous performance

Looking at how performance (dir entries per second) depends on asynchronous concurrency.

| Concurrency |    Time | Dir entries per second |
|------------:|--------:|-----------------------|
|           1 | 8:56,39 | █ 243                 |
|           2 | 4:12,27 | ██ 516                |
|           5 | 1:17,07 | █████ 1690            |
|          10 |   36,13 | ██████████ 3605       |
|          15 |   23,93 | █████████████████ 5444|
|          20 |   20,94 | ███████████████████ 6221|
|          30 |   19,96 | ████████████████████ 6525|
|          40 |   19,55 | █████████████████████ 6662|
|          50 |   21,70 | ███████████████████ 6003|
|         100 |   24,12 | █████████████████ 5400|

[These numbers are from a production system. Other workflows may have interfered.]

```
(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time bash -c "for i in {1..10} ; do python3 test-httpx-async.py 1 | wc -l ; done | uniq" 
   13027
bash -c   25,42s user 5,48s system 5% cpu 8:56,39 total

(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time bash -c "for i in {1..10} ; do python3 test-httpx-async.py 2 | wc -l ; done | uniq"
   13027
bash -c   26,68s user 5,93s system 12% cpu 4:12,27 total

(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time bash -c "for i in {1..10} ; do python3 test-httpx-async.py 5 | wc -l ; done | uniq"
   13027
bash -c   17,76s user 3,52s system 27% cpu 1:17,07 total

(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time bash -c "for i in {1..10} ; do python3 test-httpx-async.py 10 | wc -l ; done | uniq"
   13027
bash -c   11,24s user 1,81s system 36% cpu 36,125 total

(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time bash -c "for i in {1..10} ; do python3 test-httpx-async.py 15 | wc -l ; done | uniq"
   13027
bash -c   9,51s user 1,37s system 45% cpu 23,934 total

(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time bash -c "for i in {1..10} ; do python3 test-httpx-async.py 20 | wc -l ; done | uniq"
   13027
bash -c   7,81s user 1,17s system 42% cpu 20,942 total

(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time bash -c "for i in {1..10} ; do python3 test-httpx-async.py 30 | wc -l ; done | uniq"
   13027
bash -c   11,07s user 1,59s system 63% cpu 19,964 total

(venv) [onno@mylaptop ~/git/Ada-dCacheScripts] % time bash -c "for i in {1..10} ; do python3 test-httpx-async.py 40 | wc -l ; done | uniq"
   13027
bash -c   12,63s user 1,57s system 72% cpu 19,552 total
```

### Concurrency analysis

Asynchronous execution can significantly speed up directory listings. Other API operations, such as staging, are handled by the dCache bulk service, so parallelism is not required there.

While doing these tests, I looked at the load on the API node and the database server. The load increased visibly but the level was not alarming. The bottleneck was most likely the PnfsManager.

Directory listings are processed by the dCache PnfsManager service. Our PnfsManager is currently configured with 24 threads for handling listings. It assigns a listing request to a thread based on a hash of the directory name. As a result, listings for the same directory are always handled by the same thread, allowing them to be combined efficiently.

However, this design also has a drawback. If one thread is occupied with listing a very large directory, all other listings mapped to that same thread must wait in the queue — even if other threads are idle. This can cause performance degradation and timeouts when listing directories containing on the order of a million entries.

If multiple such large listings are started in parallel, the situation can worsen: several threads may become saturated, causing many other listing requests to queue up and potentially leading to further timeouts.

In conclusion, a moderate level of concurrency (around 10) can significantly improve performance when listing many small directories. For very large directories, however, concurrency should be kept low—or even limited to 1. I would therefore recommend a default concurrency of 1, while allowing users to increase it up to 10, with a clear warning about the potential impact on other users.
