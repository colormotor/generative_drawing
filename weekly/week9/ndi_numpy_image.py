
''''
NDI Sender example using py5canvas and NDIlib
To run you need to install the NDI SDK (system wide) on your machine from:
https://ndi.video/for-developers/ndi-sdk/
And then the ndi-python package with
pip install ndi-python
'''

from py5canvas import *


import NDIlib as ndi
import numpy as np
from PIL import Image
import time

def setup_ndi(name="py5canvas NDI Sender"):
    """Initialize NDI for sending video frames once.
    The sender is stored on the NDIlib module (which stays cached in
    sys.modules) so it survives sketch reloads: py5canvas re-creates the
    sketch globals on every reload, and re-creating a sender with the same
    name would fail (`send_create` returns None while the old sender with
    that name is still alive).
    """
    print("Setting up NDI sender...")
    if getattr(ndi, "_send", None) is None:
        if not ndi.initialize():
            print("Cannot initialize NDI")
            return

        send_settings = ndi.SendCreate()
        send_settings.ndi_name = name
        ndi._send = ndi.send_create(send_settings)

        if ndi._send is None:
            print("Could not initialize NDI sender")


def send_ndi():
    if getattr(ndi, "_send", None) is None:
        print("NDI sender not initialized")
        return

    img = get_image().convert('RGBA')
    video_frame = ndi.VideoFrameV2()
    video_frame.data = np.array(img, dtype=np.uint8)
    video_frame.FourCC = ndi.FOURCC_VIDEO_TYPE_RGBA
    ndi.send_send_video_v2(ndi._send, video_frame)


def setup_ndi_receive(source_name=None, timeout_ms=10000):
    """Initialize NDI for receiving video frames once.
    If source_name is None, connects to the first available source.
    Like the sender, the receiver and its source finder are stored on the
    NDIlib module so they survive sketch reloads (keeping the source
    connection alive instead of re-scanning on every reload).
    """
    print("Setting up NDI receiver...")
    if getattr(ndi, "_recv", None) is None:
        if not ndi.initialize():
            print("Cannot initialize NDI")
            return

        if getattr(ndi, "_finder", None) is None:
            ndi._finder = ndi.find_create_v2()
        if ndi._finder is None:
            print("Could not initialize NDI finder")
            return

        source = None
        start_ms = time.time() * 1000
        while source is None:
            if not ndi.find_wait_for_sources(ndi._finder, 1000):
                continue
            sources = ndi.find_get_current_sources(ndi._finder)
            if source_name is None:
                if len(sources) > 0:
                    source = sources[0]
                    print(f"Found NDI source: {source.ndi_name}")
            else:
                for s in sources:
                    if source_name in s.ndi_name:
                        source = s
                        print(f"Found NDI source: {source.ndi_name}")
                        break
            if time.time() * 1000 - start_ms > timeout_ms:
                break

        if source is None:
            if source_name is None:
                print("No NDI sources found")
            else:
                print(f"Could not find NDI source matching '{source_name}'")
            return

        recv_settings = ndi.RecvCreateV3()
        recv_settings.color_format = ndi.RECV_COLOR_FORMAT_RGBX_RGBA
        recv_settings.bandwidth = ndi.RECV_BANDWIDTH_HIGHEST
        recv_settings.allow_video_fields = True
        recv_settings.source_to_connect_to = source

        ndi._recv = ndi.recv_create_v3(recv_settings)
        if ndi._recv is None:
            print("Could not initialize NDI receiver")


def receive_ndi():
    """Capture the latest NDI video frame and return it as a PIL Image.
    Returns None if no new frame is available or receiver is not initialized.
    """
    if getattr(ndi, "_recv", None) is None:
        print("NDI receiver not initialized")
        return None

    t, v, a, m = ndi.recv_capture_v3(ndi._recv, 0)

    if t == ndi.FRAME_TYPE_VIDEO:
        if v is not None and v.data is not None:
            frame = Image.fromarray(v.data).convert('RGBA')
            ndi.recv_free_video_v2(ndi._recv, v)
            ndi._last_frame = frame  # Stored on `ndi` so it survives reloads
            return frame
        if v is not None:
            ndi.recv_free_video_v2(ndi._recv, v)
    elif t == ndi.FRAME_TYPE_AUDIO:
        if a is not None:
            ndi.recv_free_audio_v3(ndi._recv, a)
    elif t == ndi.FRAME_TYPE_METADATA:
        if m is not None:
            ndi.recv_free_metadata(ndi._recv, m)

    return getattr(ndi, "_last_frame", None)

def parameters():
    return {'mode': 0,
            }

def normalize_image(im):
    return (im - im.min())/(im.max() - im.min())
    

def setup():
    create_canvas(300, 300) #1024, 1024) #512, 512)
    setup_ndi()


def draw():
    background(0)
    
    t = frame_count/200
    # Get two grids one for x's and one for y's 
    x, y = np.meshgrid(np.linspace(-1, 1, width), np.linspace(-1, 1, height))
    # Convert to polar coordinates (angle, radius)
    angle = np.arctan2(y, x)
    r = sqrt(x**2 + y**2)
    #image(r)
    #return
    # Comment/uncomment for different variants
    # Spiral
    mode = params.mode
    if mode == 0:
        v = sin(10 * r + 5 * angle + t * TWO_PI * 2)
    elif mode == 1:
        # Expanding circles
        v = sin(120 * r - t * TWO_PI * 4)
    elif mode == 2:
        # Pulsing rounded squares
        v = sin((cos(x * PI * 0.5) * sin(y * PI * 0.5) + t * TWO_PI) * 10)
    elif mode == 3:
        # Trifoil warp 
        v = sin(8 * r + 6 * sin(3 * angle + t * TWO_PI) + t*TWO_PI*4)
    elif mode == 4:
        # Noisy pattern
        v = sin(noise(x*2)*5 + cos(y*4) + t*TWO_PI)
    else:
        # Ripple
        v = sin((x**2 + y**2)*10 + t*TWO_PI*3)
    
    # Draw it
    image(normalize_image(v))


    # Send frame via NDI
    send_ndi()


run()
