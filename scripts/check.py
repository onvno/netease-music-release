"""Run with Python 3, ffmpeg and ffprobe. No network operations."""
import argparse,json,subprocess as sp,sys
from pathlib import Path
def run(*args):
 return sp.check_output(list(map(str,args)),text=True).strip()
def probe(p):
 return json.loads(run('ffprobe','-v','error','-protocol_whitelist','file','-show_streams','-show_format','-of','json',p))
def decode(p,index):
 return run('ffmpeg','-nostdin','-v','error','-xerror','-protocol_whitelist','file','-i',p,'-map',index,'-f','null','-')
def limits(hz,rate,size,valid):
 issues=[];review=[]
 if not valid:issues.append('格式或扩展名不符')
 if size>=200000000:issues.append('未满足小于 200 MB 的本地标准')
 for name,value,threshold in [('采样率',hz,44100),('音频码率',rate,320000)]:
  if not value or value==threshold:review.append(name+'缺失或等于提示值，实时复核')
  elif value<threshold:issues.append(name+'低于提示值，暂停并复核')
 return dict(issues=issues,review=review,passed=False if issues else None if review else True)

def audio(p):
 m=probe(p);s,=[x for x in m['streams'] if x['codec_type']=='audio']
 f=m['format'];hz=int(s['sample_rate']) if str(s.get('sample_rate')).isdigit() else None;rate=int(s['bit_rate']) if str(s.get('bit_rate')).isdigit() else None;size=p.stat().st_size
 ext=p.suffix.lower()[1:];decode(p,'0:a:0')
 return dict(file=str(p),codec=s['codec_name'],Hz=hz,kbps=rate/1000 if rate else None,channels=s['channels'],bits=s.get('bits_per_sample'),seconds=float(f['duration']) if f.get('duration') else None,bytes=size,attached_art=any(x.get('disposition',{}).get('attached_pic') for x in m['streams']),tags=f.get('tags',{}),**limits(hz,rate,size,ext in ('wav','mp3') and ext==f['format_name']))
def cover(p):
 v=probe(p)['streams'][0];w,h=v['width'],v['height'];decode(p,'0:v:0')
 return dict(file=str(p),width=w,height=h,square=w==h,passed=min(w,h)>640 and v['codec_name']=={'.jpg':'mjpeg','.jpeg':'mjpeg','.png':'png'}.get(p.suffix.lower()))
def digest(p):
 return run('ffmpeg','-nostdin','-v','error','-i',p,'-map','0:a:0','-c:a','copy','-f','hash','-hash','sha256','-')
def clean(p,q):
 if p.suffix.lower()!='.wav' or q.suffix.lower()!='.wav':raise ValueError('WAV only')
 q.parent.mkdir(parents=True,exist_ok=True)
 sp.check_call(['ffmpeg','-nostdin','-v','error','-n','-i',str(p),'-map','0:a:0','-map_metadata','-1','-c:a','copy','-fflags','+bitexact',str(q)])
 a,b=audio(p),audio(q)
 sha=digest(p)
 if sha!=digest(q) or any(a[k]!=b[k] for k in ['Hz','bits','channels','codec','seconds']):raise ValueError('Audio mismatch')
 return dict(source=a,upload=b,audio_hash=sha,passed=b['passed'] and not b['attached_art'])
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('files',nargs='+',type=Path);parser.add_argument('--cover',type=Path);parser.add_argument('--album');parser.add_argument('--clean-wav',type=Path)
 a=parser.parse_args()
 if a.clean_wav and len(a.files)!=1:parser.error('one input per --clean-wav')
 reports=[clean(p,a.clean_wav) if a.clean_wav else audio(p) for p in a.files]
 if a.cover:reports.append(cover(a.cover))
 if a.album is not None:reports.append(dict(album=a.album,characters=len(a.album),passed=bool(a.album.strip()) and len(a.album)<=50))
 print(json.dumps(reports,ensure_ascii=False,indent=2))
 return 0 if all(x['passed'] for x in reports) else 1
if __name__=='__main__':sys.exit(main())
