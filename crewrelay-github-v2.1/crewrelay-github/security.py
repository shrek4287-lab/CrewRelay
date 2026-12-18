"""ASGI request size guard: protects multipart parsing as well as JSON endpoints."""
from starlette.responses import JSONResponse
class BodyLimitMiddleware:
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope['method'] not in ('POST','PUT','PATCH'):
            return await self.app(scope,receive,send)
        path=scope.get('path','')
        limit=11*1024*1024 if path.endswith('/attachments') else 1024*1024
        headers=dict(scope.get('headers',[]))
        try: declared=int(headers.get(b'content-length',b'0'))
        except ValueError: declared=limit+1
        if declared>limit:
            return await JSONResponse({'detail':'Request is too large'},413)(scope,receive,send)
        chunks=[]; size=0
        while True:
            message=await receive()
            if message['type']=='http.disconnect': return
            chunk=message.get('body',b''); size+=len(chunk)
            if size>limit: return await JSONResponse({'detail':'Request is too large'},413)(scope,receive,send)
            chunks.append(chunk)
            if not message.get('more_body'): break
        body=b''.join(chunks); delivered=False
        async def replay():
            nonlocal delivered
            if not delivered:
                delivered=True
                return {'type':'http.request','body':body,'more_body':False}
            return await receive()
        await self.app(scope,replay,send)
