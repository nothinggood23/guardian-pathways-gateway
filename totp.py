"""RFC 6238 TOTP utilities using Python's standard library."""
import base64,hashlib,hmac,secrets,struct,time
def generate_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode('ascii').rstrip('=')
def _decode(secret):
    if not isinstance(secret,str) or len(secret)!=32:
        raise ValueError('Invalid TOTP secret')
    return base64.b32decode(secret,casefold=True)
def code(secret,at=None):
    timestamp=int(time.time() if at is None else at)
    key=_decode(secret)
    counter=struct.pack('>Q',timestamp//30)
    digest=hmac.new(key,counter,hashlib.sha1).digest()
    offset=digest[-1]&15
    value=(struct.unpack('>I',digest[offset:offset+4])[0]&0x7fffffff)%1000000
    return f'{value:06d}'
def verify(secret,value,at=None):
    if not isinstance(value,str) or len(value)!=6 or not value.isascii() or not value.isdecimal():
        return False
    now=int(time.time() if at is None else at)
    try:
        return any(hmac.compare_digest(code(secret,now+delta*30),value) for delta in (-1,0,1))
    except (ValueError,TypeError):
        return False
