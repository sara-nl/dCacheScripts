from dcachefs import dCacheFileSystem
import os
import time

# First copy testfile to dCache:
os.system("rclone -P copyto --config=tokenfile_prod.conf testfile tokenfile_prod:/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/testfile")


s = time.process_time() # start time

api_url = 'https://dcacheview.grid.surfsara.nl:22880/api/v1'

# read authentication token
with open('macaroon.dat') as f:
    token = f.read().strip()

fs = dCacheFileSystem(api_url=api_url, token=token)

# whoami
# not implemented

# list file
out = fs.ls('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile', detail=False)
print("list file:")
print(out)

# list directory
out = fs.ls('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test', detail=False)
print("list dir:")
print(out)

# longlist [missing locality information]
out = fs.ls('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test')
print("longlist dir:")
print(out)

# mkdir
# not implemented

# mv
out = fs.mv('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile', '/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile_tmp' )
print("mv:")
print(out)

# mv back
fs.mv('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile_tmp', '/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile' )

# delete
out = fs.rm('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/testfile')
print("delete:")
print(out)

# checksum
out = fs.checksum('/pnfs/grid.sara.nl/data/users/hailih/disk/integration_test/1GBfile')
print("checksum:")
print(out)

# stage 
# not implemented

# unstage
# not implemented

e = time.process_time() # end time
print(e - s, "seconds")