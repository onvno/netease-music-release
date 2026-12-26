"""Local, read-only release rehearsal. No account or network functions."""
import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path
from check import audio, cover

def compare(data, label, saved, errors, review, logs, track=False):
    record = data.get('readback') or {}
    loaded, before, after = (record.get(k) or {} for k in ('loaded','before','after'))
    if not all(isinstance(v,dict) for v in (loaded,before,after)):
        raise ValueError('快照需要 JSON 对象')
    required = saved or bool(before or after or record.get('saved_ref') or record.get('reloaded_ref'))
    if not required and not loaded:
        return
    entry = {'scope':label.strip(), 'status':'仅初见'}
    logs.append(entry)
    if not track and str(record.get('not_applicable_reason') or '').strip() and not (loaded or before or after):
        entry['status']='人工标注不适用，待核对'
        review.append(label+'确认不适用原因')
        return
    for stage, observed in [('loaded',loaded),('before',before),('after',after)]:
        conflicts=[k for k in observed if k in data and data[k] is not None
                   and data[k]!=observed[k]]
        if conflicts:
            errors.append(label+stage+' 与资料冲突 '+', '.join(conflicts))
    if not required:
        return
    ref=record.get('saved_ref')
    other=record.get('reloaded_ref')
    if ref and other and ref!=other:
        errors.append(label+'回读对象不一致，停止并查重')
        entry['status']='对象不同'
        return
    if not before or not after:
        entry['status']='缺少保存前或回读快照'
        review.append(label+'需在授权范围内回读，不能推断保存结果')
        return
    diff=sorted(k for k in set(before)|set(after)
                if k not in before or k not in after or before[k]!=after[k])
    if diff:
        errors.append(label+'保存前后差异或缺项 '+', '.join(diff))
        entry['differences']=diff
        entry['status']='差异待核实'
    elif not (ref and other and before and after and record.get('full_check') is True):
        review.append(label+'保存后需重新载入同一对象并逐项核对')
        entry['status']='回读未完整验证'
    else:
        entry['status']='记录的前后值相同，人工标记已核对'

def inspect(doc, base):
    album, tracks = doc['album'], doc['tracks']
    if not isinstance(album, dict) or not isinstance(tracks, list):
        raise ValueError('album 必须是对象，tracks 必须是数组')
    errors, review, files = [], [], []
    result = dict(mode='dry-run', external_actions=[], authorized=False,
                  route='普通专辑', readback=[], files=files, blockers=errors, verify=review,
                  optional_edit_page=['别名','单曲封面','情绪','场景'],
                  stop='本地报告后停止。未授权上传、保存、签约、提交、发布、宣传或重新申请。')
    def missing(data, keys, label):
        fields=[key for key in keys.split() if data.get(key) in (None,[],{}) or
                isinstance(data.get(key),str) and not data[key].strip()]
        if fields:
            review.append(label+'待核实（不等于平台必填） '+', '.join(fields))
    def asset(name, fn, label):
        if not name:
            errors.append(label+'缺文件路径')
            return
        try:
            path=(base/name).resolve()
            if not path.is_file():
                raise ValueError('文件不存在')
            data=fn(path)
            data['file']=name
            data.pop('tags',None)
            files.append(data)
            if data['passed'] is False:
                errors.append(label+' '+str(data.get('issues','封面格式或尺寸不符')))
            review.extend(label+' '+x for x in data.get('review',[]))
        except (OSError,ValueError,KeyError,IndexError,subprocess.SubprocessError) as e:
            errors.append(label+'无法核验 '+str(e))
    if doc.get('route')!='普通专辑':
        errors.append('仅支持普通专辑，未确认或数字专辑请停止')
        return result
    missing(doc,'account rights authorization_terms','账号、权属与签约')
    if doc.get('proposed_fields'):
        review.append('建议值待确认 '+', '.join(doc['proposed_fields']))
    if doc.get('audio_choice_confirmed') is not True:
        review.append('确认每曲唯一音源或文件版本')
    if album.get('mode')=='new':
        for key,lo,hi in [('name',1,50),('description',10,2000)]:
            text=album.get(key) or ''
            result[key+'_length']=len(text)
            if not text.strip() or not lo<=len(text)<=hi:
                errors.append(f'album.{key} 需 {lo}–{hi} 字')
        asset(album.get('cover'),cover,'专辑封面')
        if album.get('type') not in ('专辑','EP','Single','精选集','合集'):
            review.append('确认专辑类型，其他类型对照后台')
        if album.get('version') not in ('录音室版','现场版','伴奏版','Remix','DEMO'):
            review.append('确认专辑版本')
        try:
            datetime.date.fromisoformat(album.get('release_date') or '')
        except ValueError:
            review.append('补充或校正发行日期 YYYY-MM-DD')
        missing(album,'artist','专辑艺人')
    elif album.get('mode')=='existing':
        missing(album,'id name','已有专辑定位')
    else:
        errors.append('选择 new 或 existing')
    if not tracks:
        errors.append('缺少曲目')
    seen=set()
    saved=doc.get('save_observed') is True or any(
        any((x.get('readback') or {}).get(k) for k in ('before','after','saved_ref','reloaded_ref'))
        for x in [album,doc.get('promotion',{}),*tracks])
    for obj,scope in [(album,'专辑资料 '),(doc.get('promotion',{}),'宣传内容 ')]:
        compare(obj,scope,saved,errors,review,result['readback'])
    if not saved:
        result['recovery_note']='未提供本轮保存证据，不能推断歌曲、专辑或宣传的恢复情况'
    for i,t in enumerate(tracks,1):
        label=f"曲目{i} {t.get('title') or ''} "
        origin=t.get('source')
        if origin=='local':
            review.append(label+'上传前查重，已有匹配草稿则核对后复用')
            asset(t.get('file'),audio,label)
            if t.get('file'):
                path=(base/t['file']).resolve()
                if path in seen:review.append(label+'重复音频路径')
                seen.add(path)
        elif origin in ('tianyin','draft'):
            missing(t,'source_ref',label)
            ref=str(t.get('source_ref') or '').strip()
            if ref:
                if (origin,ref) in seen:errors.append(label+'重复来源标识，停止载入')
                seen.add((origin,ref))
            review.append(label+('核对草稿及已载入状态，展开详情，勿重复上传' if origin=='draft' else '核对天音作品与版本，未执行导入'))
        else:
            errors.append(label+'来源未确认')
        compare(t,label,saved,errors,review,result['readback'],track=True)
        missing(t,'title artist song_type version is_singer language style lyrics_mode',label+'新歌详情')
        missing(t,'publish_mode',label+'旧编辑页线索')
        missing(t,'composer arranger lyricist performer master_owner rights',label+'署名与授权（独立于界面显隐）')
        basis=t.get('fact_basis') or {}
        keys=('song_type','version','artist','is_singer','ai_usage','composer','arranger','lyricist','performer')
        missing(basis,' '.join(k for k in keys if t.get(k) is not None),label+'事实依据，不能采用默认值')
        if t.get('song_type')=='原创':
            missing(t,'original_basis',label+'本人原创或已获词曲授权')
        if not isinstance(t.get('ai_usage'),bool):
            review.append(label+'逐曲确认 AI 事实，不能沿用默认或历史勾选')
        elif t['ai_usage']:
            missing(t,'ai_tools ai_option ai_scope ai_rights ai_requirements',label+'AI 作品')
            if t.get('ai_tools') in ('其他',['其他']):
                review.append(label+'其他不是实际工具名称，需补充 ai_tools')
            review.append(label+'样本显示工具、隐藏作曲编曲，复核实时页面')
            if t.get('ai_option')=='其他' or t.get('ai_tools') in ('其他',['其他']):
                review.append(label+'“其他”后续未验证，核实真实工具与页面要求后再继续')
        else:
            review.append(label+'样本显示作曲编曲，核实身份与当前页面')
            if t.get('ai_tools') or t.get('ai_option'):
                errors.append(label+'AI 否与工具记录并存，先核实')
        if t.get('is_singer') is not None and not isinstance(t['is_singer'],bool):
            review.append(label+'我是演唱者须按事实填写布尔值')
        if t.get('publish_mode')=='定时':
            missing(t,'publish_at timezone',label+'定时')
    if doc.get('promotion',{}).get('notify_fans') or doc.get('promotion',{}).get('post_note'):
        review.append('宣传意向不构成发送授权')
    result['unverified']=['新歌详情必填与校验、其他工具分支','草稿恢复范围与差异原因','下一步效果','宣传默认值、必填性与联动','协议细节','提交、审核与发布结果']
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--dry-run',type=Path,required=True)
    path=parser.parse_args().dry_run.resolve()
    try:
        report=inspect(json.loads(path.read_text(encoding='utf-8')),path.parent)
    except (ValueError,KeyError,TypeError,AttributeError,OSError) as e:
        parser.error(str(e))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    sys.exit(int(bool(report['blockers'] or report['verify'])))
