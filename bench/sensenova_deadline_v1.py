"""Bound native collection transport by the user's absolute timebox."""
import base64
import json
import time


class TransportInterrupted(TimeoutError):
    code=504

    def __init__(self, partial=b'', message='Provider stream timed out before its recorded deadline.'):
        super().__init__(message)
        self.partial=partial

    def read(self):
        return json.dumps({'error':{'message':str(self)},
                           'partial_response_base64':base64.b64encode(self.partial).decode()}).encode()


class DeadlineExceeded(TransportInterrupted):
    code=408

    def __init__(self, partial=b''):
        super().__init__(partial,'Collection deadline reached; no further inference is authorized.')


def remaining(deadline, clock=time.time):
    value=deadline-clock()
    if value<=0:raise DeadlineExceeded()
    return value


def read_response(response, deadline, clock=time.time):
    # urllib's ordinary timeout is per socket operation. Recompute it for
    # every buffered read so a trickling stream cannot extend the timebox.
    closed=getattr(response,'isclosed',lambda:False)
    if closed():return b''
    sock=response.fp.raw._sock
    chunks=[]
    try:
        while True:
            if closed():return b''.join(chunks)
            sock.settimeout(remaining(deadline,clock))
            data=response.read1(65536)
            if not data:return b''.join(chunks)
            chunks.append(data)
    except DeadlineExceeded as error:
        raise DeadlineExceeded(b''.join(chunks)) from error
    except TimeoutError as error:
        stopped=DeadlineExceeded if clock()>=deadline else TransportInterrupted
        raise stopped(b''.join(chunks)) from error
