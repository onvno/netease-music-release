# 网易云音乐发行预检 Skill

**试用版 · 按需使用**。为网易云音乐人普通专辑整理资料、检查素材、核对草稿回读差异。脚本仅做离线检查，不登录平台，也没有上传、签约或提交功能。数字专辑未覆盖。

## 单次使用

在仓库根目录启动 Codex，明确要求「读取当前目录 SKILL.md，为指定发行目录做本地 dry-run，列出缺项和停止点」。在其他项目中可直接提供本仓库 SKILL.md 的绝对路径。无需注册到全局目录。

## 本地检查

需要 Python 3.9+、ffmpeg 和 ffprobe。将发行资料放在仓库外。以下命令从仓库根目录执行。

```sh
mkdir -p ../release
cp -n scripts/template.json ../release/发行资料.json
```

编辑副本，选择专辑模式 new 或 existing。每首歌一条 tracks 记录。source 选 local 时 file 相对于发行资料所在目录。已有草稿选 draft，天音选 tianyin，填入可核对的 source_ref。未知保持 null，不根据页面默认值猜测事实。

```sh
python3 -B scripts/dry_run.py --dry-run ../release/发行资料.json
python3 -B scripts/test_preflight.py -v
```

退出码 0 表示本地检查未列出问题，1 表示需要处理或核实，2 表示参数或资料结构错误。空模板返回 1 属于预期。报告只在本地使用，勿将账号资料、歌曲、授权证明或回读快照提交到 Git。

## 试用边界

[操作说明](SKILL.md) · [字段来源与停止点](references/流程与清单.md) · [资料模板](scripts/template.json)

平台界面可能变化，须按实际页面复核。下一次发歌请先验证草稿复用、AI 声明、署名及各区回读结果。签约和提交等步骤尚未实测。即使预检通过，也不代表平台接受或获得任何发布授权。
