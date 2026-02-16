from ada import AdaClient
import os
import time

# First copy testfile to dCache:
# os.system("rclone -P copyto --config=tokenfile_prod.conf testfile tokenfile_prod:/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/testfile")


s = time.process_time() # start time

api_url = 'https://dcacheview.grid.surfsara.nl:22880/api/v1'

###
client =  AdaClient(api=api_url, tokenfile='macaroon.dat')

# whoami
out = client.whoami()
print("whoami:")
print(out)

# list file
out = client.list('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile')
print("list file:")
print(out)

# list directory
out = client.list('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test')
print("list dir:")
print(out)

# longlist
out = client.longlist('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test')
print("longlist dir:")
print(out)

# mkdir
out = client.mkdir('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/testdir')
print("mkir:")
print(out)

# mv
out = client.mv('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile', '/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile_tmp' )
print("mv:")
print(out)

# mv back
client.mv('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile_tmp', '/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile' )

# delete
out = client.delete('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/testdir')
print("delete:")
print(out)

# checksum
out = client.checksum('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile')
print("checksum:")
print(out)

# # stage 
# out = client.stage('/pnfs/grid.sara.nl/data/users/hailih/tape/integration_test/1GBfile')
# print("stage:")
# print(out)

# # unstage
# out = client.unstage('/pnfs/grid.sara.nl/data/users/hailih/tape/integration_test/1GBfile')
# print("unstage:")
# print(out)

e = time.process_time() # end time
print(e - s, "seconds")