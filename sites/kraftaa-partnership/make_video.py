"""Create the original 120-second narrated Kraftaa invitation using local assets."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import json, subprocess, textwrap, wave

ROOT=Path(__file__).resolve().parent
BUILD=ROOT/'video-build'; BUILD.mkdir(exist_ok=True)
ASSETS=ROOT/'dist'/'assets'
SCENES=[
('A CREATOR PARTNERSHIP INVITATION','Your stream.\nOur next chapter.','A creator partnership with Kraftaa',
 'You have built a community around the moments that matter. Kraftaa can help your best moments live beyond the stream, with a creator partnership built around useful tools and shared growth.'),
('FROM RECORDING TO CLIP','Give great moments\na second life.','Upload · Review · Caption · Export',
 'Start with a stream recording you are entitled to use. Create short clips, review the captions, and choose what to publish. You keep your creative voice, and every demonstration reflects your real experience with the product.'),
('SIX WAYS TO COLLABORATE','Choose the role\nthat fits you.','Test · Refer · Create · Teach · Produce · Build',
 'There are six ways to collaborate: test the product, refer your community, create campaigns, lead workshops, run a clipping team, or explore a VIP strategic role. Each route has its own agreed contribution and reward.'),
('COMMUNITY PARTNER / PROPOSED PILOT','Recommend it.\nShare in the value.','20% of eligible first-purchase revenue',
 'Our proposed community pilot pays twenty percent of eligible first-purchase revenue from attributed customers. Discounts, taxes, refunds and chargebacks are excluded. We agree tracking and payment terms before launch, and clearly disclose the partnership to viewers.'),
('VIP / BY INDIVIDUAL AGREEMENT','More room\nto create.','Personal-use access for the active VIP term',
 'A VIP agreement can include unlimited personal-use credits during its active term, a named contact and product feedback sessions. Standard processing limits still apply. Client work, resale and shared team use require a separate agreement.'),
('TWO DISTINCT STRATEGIC ROUTES','Bring your influence.\nOr invest in the vision.','Strategic work and capital are agreed separately',
 'For a deeper relationship, we can discuss equity for sustained strategic work, a capital investment, or both. The percentage, vesting and investment terms are negotiated separately. Followers do not automatically become ownership, and returns are not guaranteed.'),
('YOUR NEXT CHAPTER STARTS HERE','Start small.\nMake it count.','300 sponsored credits · A measured pilot',
 'Start with a thirty-day pilot: three hundred sponsored credits, an honest walkthrough, a live mention and a community demonstration. Together, we review clip quality, feedback, attributed purchases and the cost of delivering the partnership.'),
('LET’S BUILD SOMETHING WORTH SHARING','Your next chapter\nstarts here.','support@kraftaa.com',
 'If the fit is right, we agree the next chapter together. Choose your route in the playbook and prepare a brief for Kraftaa. This is an invitation to discuss a partnership. Final benefits and commitments require a written agreement.')]

data=[dict(kicker=s[0],title=s[1],subtitle=s[2],narration=s[3],start=i*15,end=(i+1)*15) for i,s in enumerate(SCENES)]
(ASSETS/'video-script.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
(ASSETS/'video-script.txt').write_text('\n\n'.join(f'{i*15:03d}–{(i+1)*15:03d} seconds | {s[0]}\n{s[3]}' for i,s in enumerate(SCENES)),encoding='utf-8')

def font(size,bold=False): return ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf' if bold else 'C:/Windows/Fonts/segoeui.ttf',size)
INK='#102722'; LIGHT='#edf8ef'; TEAL='#b7f5dc'; MUTED='#99b8a7'; ORANGE='#ff956b'
for i,s in enumerate(SCENES):
    im=Image.new('RGB',(1280,720),INK); d=ImageDraw.Draw(im)
    for radius in (170,250,330): d.ellipse((1050-radius,300-radius,1050+radius,300+radius),outline='#2d4d3f',width=2)
    d.rounded_rectangle((48,40,190,80),radius=6,fill='#214536')
    d.text((66,44),'Kraftaa.',font=font(26,True),fill=LIGHT)
    d.text((220,51),'CREATOR PARTNERSHIPS',font=font(15),fill=MUTED)
    d.text((1045,51),'CREATOR PARTNERSHIPS',font=font(15,True),fill=TEAL)
    d.text((70,158),s[0],font=font(16,True),fill=TEAL)
    d.multiline_text((65,207),s[1],font=font(66,True),fill=LIGHT,spacing=0)
    d.text((70,382),s[2],font=font(23),fill=MUTED)
    if i in (0,1,4,6):
        d.rounded_rectangle((943,159,1148,455),radius=18,fill='#b7f5dc')
        d.rounded_rectangle((965,187,1126,425),radius=10,fill='#214536')
        d.text((987,211),'YOU',font=font(58,True),fill=TEAL)
        d.text((987,294),'YOUR',font=font(25,True),fill=LIGHT)
        d.text((987,328),'MOMENT.',font=font(25,True),fill=LIGHT)
        d.rounded_rectangle((980,385,1110,400),radius=5,fill=ORANGE)
    elif i==3:
        d.text((908,222),'20%',font=font(100,True),fill=TEAL)
        d.text((956,354),'PROPOSED',font=font(16,True),fill=MUTED)
    elif i==2:
        for j,label in enumerate(('CREATE','CONNECT','GROW')):
            d.rounded_rectangle((920,185+j*88,1165,248+j*88),radius=9,fill=('#b7f5dc','#d6dfb9','#ff956b')[j])
            d.text((951,199+j*88),label,font=font(26,True),fill=INK)
    elif i==5:
        d.ellipse((940,210,1100,370),fill=TEAL);d.ellipse((1030,270,1190,430),outline=ORANGE,width=8)
        d.text((981,258),'+',font=font(48,True),fill=INK)
    else:
        d.ellipse((958,205,1150,397),fill=TEAL)
        d.line([(1005,302),(1035,334),(1105,264)],fill=INK,width=12)
    d.line((70,480,1210,480),fill='#375647',width=1)
    d.text((70,500),'PROPOSAL FOR DISCUSSION',font=font(13),fill=MUTED)
    d.text((1030,500),f'{i*15//60:02d}:{i*15%60:02d} / 02:00',font=font(16),fill=MUTED)
    d.rectangle((0,711,int(1280*(i+1)/8),719),fill=TEAL)
    im.save(BUILD/f'scene{i}.png')
    if i==0: im.save(ASSETS/'film-poster.jpg',quality=93)
    (BUILD/f'narration{i}.txt').write_text(s[3],encoding='utf-8-sig')

speech=r'''$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
$voice.SelectVoice('Microsoft Zira Desktop')
$voice.Rate = 0
for ($scene = 0; $scene -lt 8; $scene++) {
  $outputFile = Join-Path $PSScriptRoot ('narration' + $scene + '.wav')
  $inputFile = Join-Path $PSScriptRoot ('narration' + $scene + '.txt')
  $voice.SetOutputToWaveFile($outputFile)
  $voice.Speak([System.IO.File]::ReadAllText($inputFile))
}
$voice.Dispose()
'''
(BUILD/'narrate.ps1').write_text(speech,encoding='utf-8-sig')
subprocess.run(['pwsh','-NoProfile','-File',str(BUILD/'narrate.ps1')],check=True)

def stamp(t,ass=False):
    if ass:return f'{int(t)//3600}:{int(t)//60%60:02d}:{t%60:05.2f}'
    return f'{int(t)//3600:02d}:{int(t)//60%60:02d}:{t%60:06.3f}'
vtt=['WEBVTT','']
for i,s in enumerate(SCENES):
    with wave.open(str(BUILD/f'narration{i}.wav')) as w:duration=w.getnframes()/w.getframerate()
    speed=max(1,duration/14.4); actual=duration/speed
    chunks=textwrap.wrap(s[3],width=90,break_long_words=False)
    ass=['[Script Info]','ScriptType: v4.00+','PlayResX: 1280','PlayResY: 720','[V4+ Styles]','Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding','Style: Default,Segoe UI,27,&H00FFFFFF,&H00FFFFFF,&H00102722,&H00102722,0,0,0,0,100,100,0,0,1,2,0,2,90,90,70,1','[Events]','Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
    total=sum(len(c.split()) for c in chunks); at=0
    for chunk in chunks:
        end=at+actual*len(chunk.split())/total
        ass.append(f'Dialogue: 0,{stamp(at,True)},{stamp(end,True)},Default,,0,0,0,,{chunk}')
        vtt.extend([f'{stamp(i*15+at)} --> {stamp(i*15+end)}',chunk,''])
        at=end
    (BUILD/f'scene{i}.ass').write_text('\n'.join(ass),encoding='utf-8-sig')
    af=f'atempo={speed:.6f},apad=whole_dur=15,atrim=0:15,afade=t=out:st=14.7:d=0.3'
    vf=f"scale=1280:720,fade=t=in:st=0:d=0.35,fade=t=out:st=14.65:d=0.35,ass=scene{i}.ass,format=yuv420p"
    cmd=['ffmpeg','-y','-hide_banner','-loglevel','error','-loop','1','-framerate','24','-i',f'scene{i}.png','-i',f'narration{i}.wav','-vf',vf,'-af',af,'-t','15','-c:v','libx264','-preset','fast','-crf','22','-c:a','aac','-b:a','128k','-ar','48000','-ac','2',f'segment{i}.mp4']
    subprocess.run(cmd,cwd=BUILD,check=True)
    print(f'Rendered scene {i+1}/8; narration {actual:.1f}s',flush=True)
(ASSETS/'intro.vtt').write_text('\n'.join(vtt),encoding='utf-8')
(BUILD/'concat.txt').write_text('\n'.join(f"file 'segment{i}.mp4'" for i in range(8)),encoding='utf-8')
subprocess.run(['ffmpeg','-y','-hide_banner','-loglevel','error','-f','concat','-safe','0','-i','concat.txt','-c','copy','-movflags','+faststart',str(ASSETS/'kraftaa-partnership-intro.mp4')],cwd=BUILD,check=True)
print('Created 120-second narrated film with burned-in captions.',flush=True)
