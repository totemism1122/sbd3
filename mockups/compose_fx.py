import json, subprocess, pathlib, os, numpy as np
os.chdir(pathlib.Path(__file__).resolve().parent)
from PIL import Image
clips = json.load(open("fx/clips.json"))
font = os.environ.get("KFONT", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")   # 한글 굵은 글꼴 경로
starts=[]
for n,v,t in clips:
    raw = subprocess.run(["ffmpeg","-loglevel","error","-i",v,"-vf","fps=60,scale=78:144","-f","rawvideo","-pix_fmt","rgb24","-"],capture_output=True).stdout
    fr = np.frombuffer(raw,np.uint8).reshape(-1,144,78,3).astype(int)
    dim = fr[:, 130:140, :, :].mean(axis=(1,2,3))          # 탭바 영역 밝기 — 팝업 덮개가 깔리면 어두워짐
    base = np.median(dim[:20])
    # 덮개는 탭바 전체를 고르게 어둡게 함(휴식 바는 탭바를 가리지 않음)
    idx = next(i for i in range(20, len(dim)) if dim[i] < base - 20)
    starts.append(idx/60); print(n, round(idx/60,2))
ins, fl = [], []
for i,((n,v,t),st) in enumerate(zip(clips,starts)):
    ins += ["-ss", f"{max(0,st-0.4):.3f}", "-t", "2.4", "-i", v]
    fl.append(f"[{i}:v]fps=30,scale=300:-2,pad=300:600:0:46:white,drawtext=fontfile={font}:text='{n}':fontsize=22:fontcolor=0x151920:x=(w-tw)/2:y=12,tpad=stop_mode=clone:stop_duration=1.4[v{i}]")
fl.append("".join(f"[v{i}]" for i in range(len(clips))) + f"hstack=inputs={len(clips)}[row]")
fl.append("[row]pad=iw+40:ih+20:20:10:white[out]")
subprocess.run(["ffmpeg","-y","-loglevel","error"] + ins + ["-filter_complex",";".join(fl),"-map","[out]","-c:v","libx264","-pix_fmt","yuv420p","-crf","22","-movflags","+faststart","pr-fx-preview.mp4"], check=True)
T=[0.3,0.5,0.75,1.1,1.8]
for s in T:
    subprocess.run(["ffmpeg","-y","-loglevel","error","-ss",str(s),"-i","pr-fx-preview.mp4","-frames:v","1",f"fx/still-{s}.png"],check=True)
ims=[Image.open(f'fx/still-{s}.png') for s in T]
w=ims[0].width//2; h=ims[0].height//2
o=Image.new('RGB',(w,h*len(T)),'white')
for i,im in enumerate(ims): o.paste(im.resize((w,h)),(0,h*i))
o.save('fx/stills.png'); print("ok")
