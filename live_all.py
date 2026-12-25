# live_all_fengmi.py v2026-12-19-live1（映盒适配版 2026-12-20：self.net/proxyUrl 兜底）
# 直播四合一（蜂蜜最新版 fengmi-new）：央视频 + 央视官网 + 广东广电 + 华视界
# 由 feng 提供的 2.zip 原源集成：cctv.py/gdtv.py/huashijie.py 逻辑原样保留适配；
# yangshipin.js 为最小等价移植（频道 protobuf 清单 + App/CDRM TEA cKey 取流 + 播放列表代理），
# 未移植 TV 端会话与 Web WASM 签名两路（App/CDRM 失败时无此二路兜底）。
# 频道快照内嵌自原 yangshipin.json / cctv.json。文件内签名常量均为原源自带的
# App 公开客户端签名材料，非个人账号 token。
import base64
import datetime
import hashlib
import hmac
import json
import re
import secrets
import socket
import ssl
import struct
import threading
import time
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlparse, urlsplit

from html import unescape
try:
    from base.spider import Spider as BaseSpider
except Exception:
    class BaseSpider(object):
        pass

VERSION = "v2026-12-19-live1"
BROWSER_UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36")

CCTV_SNAPSHOT = [{'id': 'cctv1', 'name': 'CCTV-1 综合'}, {'id': 'cctv2', 'name': 'CCTV-2 财经'}, {'id': 'cctv3', 'name': 'CCTV-3 综艺'}, {'id': 'cctv4', 'name': 'CCTV-4 中文国际（亚）'}, {'id': 'cctv5', 'name': 'CCTV-5 体育'}, {'id': 'cctv5plus', 'name': 'CCTV-5+ 体育赛事'}, {'id': 'cctv6', 'name': 'CCTV-6 电影'}, {'id': 'cctv7', 'name': 'CCTV-7 国防军事'}, {'id': 'cctv8', 'name': 'CCTV-8 电视剧'}, {'id': 'cctvjilu', 'name': 'CCTV-9 纪录'}, {'id': 'cctv10', 'name': 'CCTV-10 科教'}, {'id': 'cctv11', 'name': 'CCTV-11 戏曲'}, {'id': 'cctv12', 'name': 'CCTV-12 社会与法'}, {'id': 'cctv13', 'name': 'CCTV-13 新闻'}, {'id': 'cctvchild', 'name': 'CCTV-14 少儿'}, {'id': 'cctv15', 'name': 'CCTV-15 音乐'}, {'id': 'cctv16', 'name': 'CCTV-16 奥林匹克'}, {'id': 'cctv17', 'name': 'CCTV-17 农业农村'}, {'id': 'cctveurope', 'name': 'CCTV-4 中文国际（欧）'}, {'id': 'cctvamerica', 'name': 'CCTV-4 中文国际（美）'}]
YSP_SNAPSHOT = [{'name': 'CCTV1', 'pid': '600001859', 'cnlid': '2024078201', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/d57905b93540bd15f0c48230dbbbff7ee0d645ff539e38866e2d15c8b9f7dfcd.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV2', 'pid': '600001800', 'cnlid': '2024075401', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/20115388de0207131af17eac86c33049b95d69eaff064e55653a1b941810a006.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV3', 'pid': '600001801', 'cnlid': '2024068501', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/7b7a65c712450da3deb6ca66fbacf4f9aee00d3f20bd80eafb5ada01ec63eb3a.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV4', 'pid': '600001814', 'cnlid': '2029797101', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/f357e58fdbcc076a3d65e1f958c942b2e14f14342c60736ceed98b092d35356a.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV5', 'pid': '600001818', 'cnlid': '2024078401', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/0a6a7138952675983a3d854df7688557b286d59aa06166edae51506f9204d655.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV5+', 'pid': '600001817', 'cnlid': '2024078001', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/649ad76a90bfef55b05db9fe52e006487280f619089099d5dc971e387fc6eff0.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV6', 'pid': '600108442', 'cnlid': '2013693901', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/741515efda91f03f455df8a7da4ee11fa9329139c276435cf0a9e2af398d5bf2.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV7', 'pid': '600004092', 'cnlid': '2024072001', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/b29af94e295ebdf646cefb68122c429b9cd921f498ca20d2d8070252536f9ff9.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV8', 'pid': '600001803', 'cnlid': '2029793001', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/ad51de94426a0ba039e6dd6a8534ea98ecc813a6176bde87b4f18cc34d6d7590.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV9', 'pid': '600004078', 'cnlid': '2024078601', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/2ed1b4deeca179d5db806bb941790f82eb92a1b7299c1c38fe027f95a5caee5e.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV10', 'pid': '600001805', 'cnlid': '2024078701', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/aa6157ec65188cd41826e5a2f088c3d6d153205f5f6428258d12c59999e221aa.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV11', 'pid': '600001806', 'cnlid': '2027248701', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/ed12ed7c7a1034dae4350011fe039284c5d5a836506b28c9e32e3c75299625c0.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV12', 'pid': '600001807', 'cnlid': '2027248801', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/484083cffaa40df7e659565e8cb4d1cc740158a185512114167aa21fa0c59240.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV13', 'pid': '600001811', 'cnlid': '2029797201', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/266da7b43c03e2312186b4a999e0f060e8f15b10d2cc2c9aa32171819254cf1a.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV14', 'pid': '600001809', 'cnlid': '2027248901', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/af6b603896938dc346fbb16abfc63c12cba54b0ec9d18770a15d347d115f12d5.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV15', 'pid': '600001815', 'cnlid': '2027249001', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/2ceee92188ef684efe0d8b90839c4f3ad450d179dc64d59beff417059453af47.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV16-HD', 'pid': '600098637', 'cnlid': '2027249101', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/53793fa7bacd3a93ff6dc5d2758418985e1f952a316c335d663b572d8bdcd74d.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV16(4K）', 'pid': '600099502', 'cnlid': '2027249301', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/53793fa7bacd3a93ff6dc5d2758418985e1f952a316c335d663b572d8bdcd74d.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV17', 'pid': '600001810', 'cnlid': '2027249401', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/ddef563072f8bad2bea5b9e52674cb7b4ed50efb20c26e61994dfbdf05c1e3c0.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV4K', 'pid': '600002264', 'cnlid': '2029810301', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/3e9d06fd7244d950df5838750f1c6ac3456e172b51caca2c16d2282125b111e8.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV8K', 'pid': '600156816', 'cnlid': '2026774101', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202503/df543dd2e337be8bf6aa06342d8d790992f7ae47b89403606253436e40409031.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CGTN', 'pid': '600014550', 'cnlid': '2024181701', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/a72dff758ca1c17cd0ecc8cedc11b893d208f409d5e6302faa0e9d298848abc3.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CGTN法语频道', 'pid': '600084704', 'cnlid': '2024181801', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/a8d0046a47433d952bf6ed17062deb8bd2184ba9aec0f7781df6bf9487a3ffcf.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CGTN俄语频道', 'pid': '600084758', 'cnlid': '2024181901', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/bf0a820893cbaf20dd0333e27042e1ef9c8806e5b602b6a8c95af399db0bc77a.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CGTN阿拉伯语频道', 'pid': '600084782', 'cnlid': '2024182001', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/2e44e2aa3e7a1cedf07fd0ae59fe69e86a60a2632660a006e3e9e7397b2d107e.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CGTN西班牙语频道', 'pid': '600084744', 'cnlid': '2024182101', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202309/7c337e3dbe64402ec7e4678a619a4a6d95144e42f35161181ff78e143b7cf67a.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CGTN外语纪录频道', 'pid': '600084781', 'cnlid': '2024182301', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202309/74d3ac436a7e374879578de1d87a941fbf566d39d5632b027c5097891ed32bd5.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': False}, {'name': 'CCTV风云剧场频道', 'pid': '600099658', 'cnlid': '2025637103', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/4d549e53e6d0f632d5a633d1945280797b153e588f919221a07faa869812cc89.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV第一剧场频道', 'pid': '600099655', 'cnlid': '2026874203', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/a556bd7d93ce65e18f243a8892b5604f4faa994a4897315914216a710a706208.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV怀旧剧场频道', 'pid': '600099620', 'cnlid': '2026874303', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/5661bd04fecdb6e899f801147a22ab5d3a475bf2b62e30aec2c0023190ebc9b1.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV世界地理频道', 'pid': '600099637', 'cnlid': '2026874403', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/bb3c6c9e145d698137f5bb64a582021a01b51344b929003630eb769ea65832a9.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV风云音乐频道', 'pid': '600099660', 'cnlid': '2026874503', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/bbf1d024c5228b8dd128b0e3cb1717d173fab4ee84c3a4c8a57b1a215362ca3b.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV兵器科技频道', 'pid': '600099649', 'cnlid': '2026874603', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/4c6b6a6d3839889f34d33db3c2f80233b26b74d3489b393487635f8704e70796.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV风云足球频道', 'pid': '600099636', 'cnlid': '2026966203', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/cd1e2bb52b06a991de168733e5ff0f1d85adc8042d40c8f393f723543e5dd08a.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV高尔夫·网球频道', 'pid': '600099659', 'cnlid': '2026874703', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/cdd1b31ede7a5ad049ed53d9a072422f829e72dd062ed2c19e077fdd01699071.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV女性时尚频道', 'pid': '600099650', 'cnlid': '2026874803', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/fa28955ce8b2539d728bf4c6a13a46ff57ad76eae46627f7bcfb1ed8a613d3fc.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV央视文化精品频道', 'pid': '600099653', 'cnlid': '2026874903', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/14ac5ce40482cacd3d4b37435222bfe86af2b452a2f04ecbfc1d13d76edd7c57.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV央视台球频道', 'pid': '600099652', 'cnlid': '2026875003', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/10e14a92478011aa6c3c8562e62127f3b1908e29fcd78e4b2b24b9e6d3ec2fbc.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV电视指南频道', 'pid': '600099656', 'cnlid': '2026875103', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/244d72c0eb1615ed7d51c2f5db5a67f306aa3f58c05bc2d34de3aa7e956dc8c9.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': 'CCTV卫生健康频道', 'pid': '600099651', 'cnlid': '2025637003', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/54a6863656fdfd8f803be193ddf22441c5000a108833889816fd2d8911715ce8.png?imageMogr2/format/webp', 'type': 'yangshi', 'vip': True}, {'name': '北京卫视', 'pid': '600002309', 'cnlid': '2024052703', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/f4f23633c578beea49a3841d88d3490100f029ee349059fa532869db889872c5.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '江苏卫视', 'pid': '600002521', 'cnlid': '2024171103', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/380ad685c0c1d5b2c902246b8d2df6d3f9b45e2837abcfe493075bbded597a31.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '东方卫视', 'pid': '600002483', 'cnlid': '2024054503', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/9bd372ca292a82ce3aa08772b07efc4af1f85c21d1f268ea33440c49e9a0a488.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '浙江卫视', 'pid': '600002520', 'cnlid': '2024054703', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/a66c836bd98ba3e41a2e9a570d4b9c50dedc6839e9de333e2e78212ad505f37e.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '湖南卫视', 'pid': '600002475', 'cnlid': '2024054803', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/4120e89d3079d08aa17d382f69a2308ec70839b278367763c34a34666c75cb88.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '湖北卫视', 'pid': '600002508', 'cnlid': '2024171203', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/7a6be5a2bb1dc53a945c016ff1f525dc4a84c51db371c15c89aa55404b0ba784.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '广东卫视', 'pid': '600002485', 'cnlid': '2024060903', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/28886880a4dc0f06fb7e0a528a1def0591d61a65870e29176ede0cc92033bbfd.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '广西卫视', 'pid': '600002509', 'cnlid': '2024060703', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/54b7e97cb816bb223fe05f3fc44da2c7820eb66e8550c19d23100f2c414ecc38.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '黑龙江卫视', 'pid': '600002498', 'cnlid': '2029797003', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/d8273ae9be698ce2db21f5b886ecac95a73429593f93713c60ed8c12c38bf0d3.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '海南卫视', 'pid': '600002506', 'cnlid': '2024055603', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/6e060391fde0469801fc3d84dbf204b4f8d650d251f17d7595a6964c0bb99e81.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '重庆卫视', 'pid': '600002531', 'cnlid': '2024061103', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/657651f411de2673d1770d9a78b44c1265704f7468cc41d4be7f51d630768494.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '深圳卫视', 'pid': '600002481', 'cnlid': '2024061303', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/d59fec04c902e3581c617136d02d4b9b8c4cbe64272781ddd3525e80c823edb7.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '四川卫视', 'pid': '600002516', 'cnlid': '2024061403', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/3276a414ae0eaa0f116f2045cd913367967d0c7c1e978e8621ac3879436c6ed7.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '河南卫视', 'pid': '600002525', 'cnlid': '2029797303', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/74925962148a6d31c85808b6cd4e444c2a54bab393d2c5fc85e960b50e22fa86.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '福建东南卫视', 'pid': '600002484', 'cnlid': '2024061503', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/3208fe6564a293c21b711333fb3edb05bb5b406cff840573c9a8d839680a1579.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '贵州卫视', 'pid': '600002490', 'cnlid': '2024061603', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/4eb45f4781d33d872af027dc01c941559aab55667dd99cc5c22bef7037807b13.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '江西卫视', 'pid': '600002503', 'cnlid': '2024061703', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/3c760d0d00463855890e8a1864ea4a6b6dd66b90c29b4ac714a4b17c16519871.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '辽宁卫视', 'pid': '600002505', 'cnlid': '2024171303', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/ac4ed6058a87c101ae7147ebc38905d0cae047fb73fd277ee5049b84f52bda36.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '安徽卫视', 'pid': '600002532', 'cnlid': '2024171403', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/f35fa04b51b1ee4984b03578b65403570868ebca03c6c01e11b097f999a58d9b.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '河北卫视', 'pid': '600002493', 'cnlid': '2024171503', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/d545becdc81c60197b08c7f47380705e4665ed3fe55efc8b855e486f6e655378.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '山东卫视', 'pid': '600002513', 'cnlid': '2029787903', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202306/22d403f07a7cf5410b3ad3ddb65a11aa229a32475fac213f5344c9f0ec330ca1.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '天津卫视', 'pid': '600152137', 'cnlid': '2019927003', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202411/2642bf96eaf49fdc6b08db2cf6a3d8a7c30824bbcc199985e70e8b8846c5d14d.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '吉林卫视', 'pid': '600190405', 'cnlid': '2025561503', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202411/cfe6b0f01c7e381471b774f5a9f615e1bb70b946ad658da9ed6fcae28d752881.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '陕西卫视', 'pid': '600190400', 'cnlid': '2029795103', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202411/b63ce6fd91a92076273ea2d4679bfbe367ece51a114b54b79a66bc8de5831fa0.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '甘肃卫视', 'pid': '600190408', 'cnlid': '2025561703', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202411/ed4e35722f6d07f19274cac60eec0cc9e1205776c246a3717c2e9152025b3ddd.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '宁夏卫视', 'pid': '600190737', 'cnlid': '2025608503', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202411/8392c1ee75dca2a13f6dc0efa37519be4284764fecd65415a1a9f55b11534c5b.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '内蒙古卫视', 'pid': '600190401', 'cnlid': '2025561203', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202411/fe60396ae9ead3125d763146d8bc1e9b51ed8e19e8dc61600e28cc0b2f2d28c7.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '云南卫视', 'pid': '600190402', 'cnlid': '2025561303', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202411/907600c544719ffdaa6b6fa177d91b530dc9ce38e3dfd43a14ea7c805a7df97d.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '山西卫视', 'pid': '600190407', 'cnlid': '2025560803', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202411/d9fe4441f6adcfe9fd7ee2e45bf46d2a355b0fa48ff10dbba12978d2f8cf9780.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '青海卫视', 'pid': '600190406', 'cnlid': '2025559103', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202411/182e779878c85642049514a6e033f6be41aa8bf5f489fadc6f63dfc50863c36d.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '西藏卫视', 'pid': '600190403', 'cnlid': '2025558003', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202411/37f9668cded5cc19848cfe7dcaf717de4acc47667dde656ba2646aba372eebbe.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '中国教育电视台1频道', 'pid': '600171827', 'cnlid': '2022823801', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202412/2b9301a4795c7f23b7ec7ed651d8c7df002ce8c608168970485999b03d29f783.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}, {'name': '新疆卫视', 'pid': '600152138', 'cnlid': '2019927403', 'logo': 'https://resources.yangshipin.cn/assets/oms/image/202412/005fd504f809ab28ec8cdd5d34d3886f0611ddefa20ebcc0f3f7dc176ad528c7.png?imageMogr2/format/webp', 'type': 'weishi', 'vip': False}]


class _FallbackNet:
    """映盒等壳没有 FongMi 的 self.net 时的 requests 兜底，接口与原源用法对齐：
    req/json/cached/ws/getUserAgent。cookie 用 Session 持久化，buffer=3 返回 bytes。"""
    def __init__(self):
        self._local = threading.local()
        self._cache = {}
        self._lock = threading.Lock()

    def _session(self):
        sess = getattr(self._local, "sess", None)
        if sess is None:
            import requests
            try:
                import urllib3
                urllib3.disable_warnings()
            except Exception:
                pass
            sess = requests.Session()
            self._local.sess = sess
        return sess

    def getUserAgent(self):
        return BROWSER_UA

    def req(self, url, options=None):
        options = options or {}
        timeout = (options.get("timeout") or 10000) / 1000.0
        method = str(options.get("method") or "GET").upper()
        kwargs = {"headers": options.get("headers") or {}, "timeout": timeout,
                  "verify": False, "allow_redirects": options.get("redirect", True)}
        if options.get("params"):
            kwargs["params"] = options["params"]
        data = options.get("data")
        if data is not None:
            if options.get("postType") == "json" or isinstance(data, (dict, list)):
                kwargs["json"] = data
            else:
                kwargs["data"] = data
        try:
            r = self._session().request(method, url, **kwargs)
        except Exception as e:
            return {"code": 0, "content": "", "headers": {}, "error": str(e)}
        if options.get("buffer") == 3:
            content = r.content
        else:
            if not r.encoding or r.encoding.lower() in ("iso-8859-1",):
                r.encoding = "utf-8"
            content = r.text
        return {"code": r.status_code, "content": content,
                "headers": dict(r.headers), "error": ""}

    def json(self, url, options=None):
        r = self.req(url, options)
        if r.get("error"):
            raise ValueError(str(r["error"]))
        content = r.get("content")
        if isinstance(content, bytes):
            content = content.decode("utf-8", "ignore")
        return json.loads(content)

    def cached(self, key, options, fn):
        ttl = ((options or {}).get("ttl") or 0) / 1000.0
        now = time.time()
        with self._lock:
            hit = self._cache.get(key)
            if hit and hit[0] > now:
                return hit[1]
        value = fn()
        if ttl > 0:
            with self._lock:
                self._cache[key] = (now + ttl, value)
        return value

    def ws(self, url, options=None):
        """最小 WebSocket 客户端（纯标准库）：握手后发一条 JSON，等一条文本回应。"""
        options = options or {}
        timeout = (options.get("timeout") or 10000) / 1000.0
        u = urlsplit(url)
        host = u.hostname
        port = u.port or (443 if u.scheme == "wss" else 80)
        path = u.path or "/"
        if u.query:
            path += "?" + u.query
        deadline = time.time() + timeout
        try:
            import os
            proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY") or ""
            if proxy:
                pu = urlsplit(proxy if "://" in proxy else "http://" + proxy)
                sock = socket.create_connection(
                    (pu.hostname, pu.port or 8080), timeout=timeout)
                connect = "CONNECT {}:{} HTTP/1.1\r\nHost: {}:{}\r\n".format(
                    host, port, host, port)
                if pu.username:
                    cred = base64.b64encode("{}:{}".format(
                        unquote(pu.username), unquote(pu.password or "")).encode()).decode()
                    connect += "Proxy-Authorization: Basic {}\r\n".format(cred)
                sock.sendall((connect + "\r\n").encode())
                resp = b""
                while b"\r\n\r\n" not in resp:
                    chunk = sock.recv(4096)
                    if not chunk:
                        raise OSError("proxy CONNECT closed")
                    resp += chunk
                if b" 200" not in resp.split(b"\r\n", 1)[0]:
                    raise OSError("proxy CONNECT failed")
            else:
                sock = socket.create_connection((host, port), timeout=timeout)
            if u.scheme == "wss":
                sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
            sock.settimeout(timeout)
            key = base64.b64encode(secrets.token_bytes(16)).decode()
            lines = ["GET {} HTTP/1.1".format(path), "Host: {}:{}".format(host, port),
                     "Upgrade: websocket", "Connection: Upgrade",
                     "Sec-WebSocket-Key: " + key, "Sec-WebSocket-Version: 13"]
            for k, v in (options.get("headers") or {}).items():
                if k.lower() not in ("host", "upgrade", "connection",
                                     "sec-websocket-key", "sec-websocket-version"):
                    lines.append("{}: {}".format(k, v))
            sock.sendall(("\r\n".join(lines) + "\r\n\r\n").encode())
            buf = b""
            while b"\r\n\r\n" not in buf:
                chunk = sock.recv(4096)
                if not chunk:
                    raise OSError("ws handshake closed")
                buf += chunk
            head, _, rest = buf.partition(b"\r\n\r\n")
            status = int(head.split(b" ", 2)[1])
            if status != 101:
                return {"code": status, "content": "", "error": ""}
            payload = json.dumps(options.get("data") or {}).encode()
            mask = secrets.token_bytes(4)
            header = bytearray([0x81])
            if len(payload) < 126:
                header.append(0x80 | len(payload))
            elif len(payload) < 65536:
                header.append(0x80 | 126)
                header += struct.pack(">H", len(payload))
            else:
                header.append(0x80 | 127)
                header += struct.pack(">Q", len(payload))
            masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            sock.sendall(bytes(header) + mask + masked)
            buf = rest
            messages = []
            while time.time() < deadline and len(messages) < 8:
                while len(buf) < 2:
                    chunk = sock.recv(4096)
                    if not chunk:
                        raise OSError("ws closed")
                    buf += chunk
                fin_op, b2 = buf[0], buf[1]
                opcode = fin_op & 0x0F
                length = b2 & 0x7F
                pos = 2
                if length == 126:
                    while len(buf) < pos + 2:
                        buf += sock.recv(4096)
                    length = struct.unpack(">H", buf[pos:pos + 2])[0]
                    pos += 2
                elif length == 127:
                    while len(buf) < pos + 8:
                        buf += sock.recv(4096)
                    length = struct.unpack(">Q", buf[pos:pos + 8])[0]
                    pos += 8
                if b2 & 0x80:
                    pos += 4
                while len(buf) < pos + length:
                    chunk = sock.recv(65536)
                    if not chunk:
                        raise OSError("ws closed")
                    buf += chunk
                frame = buf[pos:pos + length]
                buf = buf[pos + length:]
                if opcode == 9:  # ping -> pong
                    pong_mask = secrets.token_bytes(4)
                    pong = bytes(b ^ pong_mask[i % 4] for i, b in enumerate(frame))
                    sock.sendall(bytes([0x8A, 0x80 | len(frame)]) + pong_mask + pong)
                    continue
                if opcode == 8:
                    break
                if opcode in (1, 2, 0):
                    messages.append(frame.decode("utf-8", "ignore"))
                    try:
                        parsed = json.loads(messages[-1])
                    except Exception:
                        parsed = None
                    if isinstance(parsed, dict) and parsed.get("wsnode"):
                        break
                    if fin_op & 0x80 and messages and parsed is not None and len(messages) >= 1:
                        # 已拿到完整 JSON 且无 wsnode 时再等一帧，避免错过目标回应
                        if len(messages) >= 2:
                            break
            sock.close()
            content = messages[-1] if messages else ""
            for m in messages:
                try:
                    if json.loads(m).get("wsnode"):
                        content = m
                        break
                except Exception:
                    pass
            return {"code": 101, "content": content, "error": ""}
        except Exception as e:
            return {"code": 0, "content": "", "error": str(e)}




def _parallel_map(fn, items, workers=4):
    try:
        from concurrent.futures import ThreadPoolExecutor
    except Exception:
        return [fn(x) for x in items]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(fn, items))


class _Sub:
    """子源基类：net/local/proxyUrl 转发宿主，proxyUrl 自动带 src 分发标记。"""
    SRC = ""
    def __init__(self, owner):
        self.owner = owner
    @property
    def net(self):
        return self.owner.net
    @property
    def local(self):
        return self.owner.local
    def proxyUrl(self, params=None):
        p = dict(params or {})
        p.setdefault("src", self.SRC)
        return self.owner.proxyUrl(p)


# ---------------- 央视官网（cctv.py 原样适配，函数作用域隔离常量） ----------------
def _load_cctv():
    HOST = "https://tv.cctv.com"
    CATALOG_URL = HOST + "/live/"
    EPG_URL = "https://api.cntv.cn/epg/getEpgInfoByChannelNew"
    PLAY_URL = "https://vdnx.live.cntv.cn/api/v3/vdn/live"
    PLAY_SECRET = "a4220a71b31746908fa3e7fdd7a6852a"
    HLS_MIME = "application/x-mpegURL"
    REQUEST_TIMEOUT = 8
    EPG_CACHE_SECONDS = 60 * 60
    TAIPEI = datetime.timezone(datetime.timedelta(hours=8))
    LOGO_URL = "https://epg.112114.xyz/logo/{}.png"
    USER_AGENT = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36"
    )
    CHANNEL_PATTERN = re.compile(
        r"^https?://tv\.cctv\.com/live/"
        r"(cctv(?:\d+|5plus|jilu|child|europe|america))/",
        re.IGNORECASE,
    )
    CHANNEL_ID_PATTERN = re.compile(
        r"^cctv(?:\d+|5plus|jilu|child|europe|america)$",
        re.IGNORECASE,
    )
    DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
    MIN_CHANNELS = 18
    LOGO_NAMES = {
        "cctv5plus": "CCTV5+",
        "cctvjilu": "CCTV9",
        "cctvchild": "CCTV14",
        "cctveurope": "CCTV4欧洲",
        "cctvamerica": "CCTV4美洲",
    }


    class _Cctv(_Sub):
        SRC = "cctv"

        def init(self, extend=""):
            self.snapshot_url = extend
            self.uid = base64.b64encode(secrets.token_bytes(18)).decode("ascii")

        def liveContent(self, url):
            channels = self._load_channels(url, self.snapshot_url)
            items = [
                self._item(channel, number)
                for number, channel in enumerate(channels, 1)
            ]
            return [{"name": "央視頻道", "channel": items}]

        def proxy(self, params):
            try:
                if params.get("type") == "epg":
                    content = self._epg(params.get("id", ""), params.get("date", ""))
                    return [200, "application/json", content]
                location = self._resolve(params.get("id", ""))
                return [302, "text/plain", "", {"Location": location}]
            except Exception as error:
                return [502, "text/plain", "央視網: " + str(error)]

        def destroy(self):
            self.uid = ""

        def _epg(self, channel_id, date):
            if not isinstance(channel_id, str) or not CHANNEL_ID_PATTERN.fullmatch(
                channel_id
            ):
                raise ValueError("invalid channel id")
            if not isinstance(date, str) or not DATE_PATTERN.fullmatch(date):
                raise ValueError("invalid date")
            return self.net.cached("epg:" + channel_id + ":" + date,
                                   {"ttl": EPG_CACHE_SECONDS * 1000, "stale": False},
                                   lambda: self._load_epg(channel_id, date))

        def _load_epg(self, channel_id, date):
            result = self._get_json(
                EPG_URL,
                params={
                    "c": channel_id,
                    "serviceId": "tvcctv",
                    "d": date.replace("-", ""),
                },
                headers={"Referer": HOST + "/", "User-Agent": USER_AGENT},
            )
            data = result.get("data") if isinstance(result, dict) else None
            channel = data.get(channel_id) if isinstance(data, dict) else None
            rows = channel.get("list") if isinstance(channel, dict) else None
            if not isinstance(rows, list):
                raise ValueError("invalid epg response")
            items = []
            for row in rows:
                if not isinstance(row, dict):
                    continue
                title = str(row.get("title") or "").strip()
                if not title:
                    continue
                try:
                    start = self._clock(row.get("startTime"))
                    end = self._clock(row.get("endTime"))
                except (TypeError, ValueError, OverflowError):
                    continue
                items.append({"title": title, "start": start, "end": end})
            content = json.dumps(
                {"date": date, "epg_data": items},
                ensure_ascii=False,
                separators=(",", ":"),
            )
            return content

        @staticmethod
        def _clock(value):
            return datetime.datetime.fromtimestamp(int(value), TAIPEI).strftime("%H:%M:%S")

        def _resolve(self, channel_id):
            if not isinstance(channel_id, str) or not CHANNEL_ID_PATTERN.fullmatch(
                channel_id
            ):
                raise ValueError("invalid channel id")
            timestamp = int(time.time() * 1000)
            nonce = secrets.randbelow(901) + 100
            digest = hashlib.md5(
                "{}{}{}{}".format(channel_id, timestamp, nonce, PLAY_SECRET).encode("utf-8")
            ).hexdigest()
            auth_key = "{}-{}-{}".format(timestamp, nonce, digest)
            result = self._get_json(
                PLAY_URL,
                params={
                    "channel": channel_id,
                    "vn": "1",
                    "pdrm": "1",
                    "uid": self.uid,
                    "hbss": str(timestamp),
                },
                headers={
                    "auth-key": auth_key,
                    "Origin": HOST,
                    "Referer": HOST + "/",
                    "User-Agent": USER_AGENT,
                    "X-Requested-With": "XMLHttpRequest",
                },
            )
            if result.get("ack") != "yes":
                raise ValueError("play api rejected channel")
            manifest = result.get("manifest") or {}
            backup = result.get("backup") or {}
            location = manifest.get("hls_cdrm") or backup.get("hls_cdrm")
            if not isinstance(location, str) or not location.startswith(
                ("http://", "https://")
            ):
                raise ValueError("missing hls manifest")
            return location

        def _load_channels(self, url, snapshot_url):
            try:
                return self._fetch_channels(url or CATALOG_URL)
            except (OSError, ValueError) as error:
                print("央視網 catalog fallback: {}".format(error))
                return self._load_snapshot(snapshot_url)

        def _fetch_channels(self, url):
            headers = {"Referer": HOST + "/", "User-Agent": USER_AGENT}
            payload = self._request(url, headers=headers, buffer=3)
            if isinstance(payload, bytes):
                payload = payload.decode("utf-8", "ignore")
            channels = []
            seen = set()
            for href, inner in re.findall(
                    r'<a\b[^>]*href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>',
                    payload, re.I | re.S):
                match = CHANNEL_PATTERN.match(urljoin(url, href))
                if not match:
                    continue
                channel_id = match.group(1).lower()
                if channel_id in seen:
                    continue
                name = " ".join(unescape(re.sub(r"<[^>]+>", " ", inner)).split())
                if not name:
                    continue
                seen.add(channel_id)
                channels.append({"id": channel_id, "name": name})
            if len(channels) < MIN_CHANNELS:
                raise ValueError("incomplete channel list")
            return channels

        def _load_snapshot(self, url):
            return [dict(c) for c in CCTV_SNAPSHOT]

        def _get_json(self, url, params=None, headers=None):
            options = {"headers": headers or {}, "timeout": REQUEST_TIMEOUT * 1000}
            if params:
                options["params"] = params
            try:
                return self.net.json(url, options)
            except Exception as error:
                raise ValueError(str(error)) from None

        def _request(self, url, params=None, headers=None, buffer=0):
            options = {
                "headers": headers or {},
                "timeout": REQUEST_TIMEOUT * 1000,
                "buffer": buffer,
            }
            if params:
                options["params"] = params
            result = self.net.req(url, options)
            if result.get("error"):
                raise OSError(str(result["error"]))
            if result["code"] >= 400:
                raise ValueError("HTTP " + str(result["code"]))
            return result["content"]

        def _item(self, channel, number):
            channel_id = str(channel["id"])
            name = str(channel["name"])
            logo_name = LOGO_NAMES.get(channel_id, channel_id.upper())
            return {
                "name": name,
                "tvgName": name,
                "tvgId": channel_id,
                "epg": self.proxyUrl({"type": "epg", "id": channel_id}) + "&date={date}",
                "number": "{:02d}".format(number),
                "logo": LOGO_URL.format(quote(logo_name, safe="")),
                "format": HLS_MIME,
                "ua": USER_AGENT,
                "urls": [self.proxyUrl({"id": channel_id})],
            }
    return _Cctv
_Cctv = _load_cctv()

# ---------------- 广东广电（gdtv.py 原样适配，函数作用域隔离常量） ----------------
def _load_gdtv():
    HOST = "https://android.itouchtv.cn"
    API_URL = "https://api.itouchtv.cn/liveservice"
    CATALOG_URL = API_URL + "/v7/tvCategoryList?pageSize=100&pageNumber=1"
    PLAY_URL = API_URL + "/v2/tvChannelPlayUrl"
    CATEGORY_IDS = {"3041", "3043", "3044"}
    NODE_HOST = "https://tcdn-api.itouchtv.cn"
    NODE_URL = NODE_HOST + "/getParam"
    WS_URL = "wss://tcdn-ws.itouchtv.cn:3800/connect"
    API_KEY = '04039368653554864194910691389924'
    # App 公開的客戶端簽名密鑰；動態簽名、節點與播放 token 不寫入檔案。
    API_SECRET = b'qmiHeB9bKgowHqxRv0prc2cPN2EwXL1HOYu3DPiYCcaYxyxdFIyT5mAfBmr0UKPO'
    APP_VERSION = "7.0.0"
    USER_AGENT = (
        "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/130.0.0.0 Mobile Safari/537.36"
    )
    REQUEST_TIMEOUT = 10
    PLAY_CACHE_SECONDS = 30
    PLAYER_HEADERS = {"User-Agent": USER_AGENT, "Referer": HOST + "/"}
    # 已確認僅顯示「請在電視端觀看」提示，依使用者要求移除。
    TV_ONLY_CHANNEL_IDS = {"1198"}


    class _LoginRequired(ValueError):
        pass


    class _Gdtv(_Sub):
        SRC = "gdtv"

        def init(self, extend=""):
            self.login_required = set()

        def liveContent(self, url):
            result = self._get(url or CATALOG_URL)
            groups = result.get("categoryTvChannelResps") if isinstance(result, dict) else None
            if not isinstance(groups, list):
                raise ValueError("廣東廣電：直播清單格式錯誤")
            categories = {}
            for group in groups:
                if not isinstance(group, dict):
                    raise ValueError("廣東廣電：頻道分類格式錯誤")
                category_id = str(group.get("categoryPk"))
                if category_id not in CATEGORY_IDS:
                    continue
                if category_id in categories:
                    raise ValueError("廣東廣電：頻道分類重複")
                categories[category_id] = group
            if set(categories) != CATEGORY_IDS:
                raise ValueError("廣東廣電：電視頻道分類清單不完整")
            result = []
            seen = {}
            number = 0
            for group in categories.values():
                group_name = str(group.get("categoryName") or "").strip()
                rows = group.get("tvChannelEntityList")
                if not group_name or not isinstance(rows, list) or not rows:
                    raise ValueError("廣東廣電：頻道分類格式錯誤")
                channels = []
                for row in rows:
                    if not isinstance(row, dict) or row.get("tvType") not in (1, 2):
                        raise ValueError("廣東廣電：頻道資料格式錯誤")
                    if row["tvType"] == 2:
                        continue
                    channel_id = self._channel_id(str(row.get("tvChannelPk") or ""))
                    name = str(row.get("channelName") or "").strip()
                    if not channel_id or not name:
                        raise ValueError("廣東廣電：頻道資料格式錯誤")
                    if channel_id in seen:
                        if seen[channel_id] != name:
                            raise ValueError("廣東廣電：重複頻道對應錯誤")
                        continue
                    seen[channel_id] = name
                    if channel_id in self.login_required or channel_id in TV_ONLY_CHANNEL_IDS:
                        continue
                    number += 1
                    channels.append({
                        "name": name,
                        "tvgName": name,
                        "tvgId": channel_id,
                        "number": "{:02d}".format(number),
                        "logo": str(row.get("coverUrl") or ""),
                        "urls": [self.proxyUrl({"id": channel_id})],
                        "parse": 0,
                        "format": "application/x-mpegURL",
                        "ua": USER_AGENT,
                        "referer": HOST + "/",
                    })
                if channels:
                    result.append({"name": group_name, "channel": channels})
            if not result:
                raise ValueError("廣東廣電：直播清單為空")
            all_channels = [channel for group in result for channel in group["channel"]]
            return [{"name": "全部頻道", "channel": all_channels}] + result

        def proxy(self, params):
            channel_id = self._channel_id(params.get("id", ""))
            if not channel_id:
                return [400, "text/plain", "廣東廣電：頻道代碼錯誤"]
            if channel_id in TV_ONLY_CHANNEL_IDS:
                return [403, "text/plain", "廣東廣電：頻道僅提供電視端觀看，已略過"]
            try:
                if channel_id in self.login_required:
                    raise _LoginRequired()
                return [302, "text/plain", "", {"Location": self._play_url(channel_id)}]
            except _LoginRequired:
                self.login_required.add(channel_id)
                return [403, "text/plain", "廣東廣電：頻道需要登入，已略過"]
            except (OSError, ValueError) as error:
                return [502, "text/plain", "廣東廣電：" + str(error)]

        @staticmethod
        def _channel_id(value):
            if isinstance(value, str) and value.isascii() and value.isdigit():
                return value.lstrip("0")
            return ""

        def _get(self, url):
            result = self.net.req(url, {
                "method": "GET", "headers": self._headers(url), "timeout": REQUEST_TIMEOUT * 1000,
            })
            if result.get("error"):
                raise ValueError("網路請求失敗：" + str(result["error"]))
            code = result.get("code") or 0
            try:
                data = json.loads(result.get("content"))
            except (TypeError, ValueError):
                if not 200 <= code < 300:
                    raise ValueError("HTTP " + str(code)) from None
                raise ValueError("廣東廣電：回應不是有效 JSON") from None
            if isinstance(data, dict) and str(data.get("errorCode")) == "403001":
                raise _LoginRequired()
            if not 200 <= code < 300:
                raise ValueError("HTTP " + str(code))
            return data

        def _play_url(self, channel_id):
            return self.net.cached("play:" + channel_id, {"ttl": PLAY_CACHE_SECONDS * 1000, "stale": False},
                                   lambda: self._resolve(channel_id))

        def _resolve(self, channel_id):
            result = self._get(NODE_URL)
            node = result.get("node") if isinstance(result, dict) else None
            if not isinstance(node, str) or not node:
                raise ValueError("直播參數格式錯誤")
            if node.endswith("-1"):
                node = self._ws_node(node)
            url = PLAY_URL + "?" + urlencode({"channelId": channel_id, "node": node})
            result = self._get(url)
            stream = result.get("videoUrl") if isinstance(result, dict) else None
            parsed = urlsplit(stream) if isinstance(stream, str) else None
            if parsed is None or parsed.scheme not in ("http", "https") or not parsed.hostname:
                raise ValueError("播放地址為空或格式錯誤")
            return stream

        def _ws_node(self, node):
            response = self.net.ws(WS_URL, {
                "headers": self._headers(NODE_HOST),
                "data": {"route": "getwsparam", "message": node},
                "timeout": REQUEST_TIMEOUT * 1000,
            })
            if response.get("error"):
                raise ValueError("網路請求失敗：" + str(response["error"]))
            if response.get("code") != 101:
                raise ValueError("HTTP " + str(response.get("code") or "無回應"))
            result = json.loads(response["content"])
            wsnode = result.get("wsnode") if isinstance(result, dict) else None
            if (not isinstance(result, dict) or result.get("status") != 201
                    or not isinstance(wsnode, str) or not wsnode):
                raise ValueError("直播參數回應錯誤")
            return wsnode

        def _headers(self, url):
            timestamp = str(int(time.time() * 1000))
            message = "GET\n" + url + "\n" + timestamp + "\n"
            signature = base64.b64encode(
                hmac.new(API_SECRET, message.encode("utf-8"), hashlib.sha256).digest()
            ).decode("ascii")
            return {
                **PLAYER_HEADERS,
                "X-ITOUCHTV-Ca-Key": API_KEY,
                "X-ITOUCHTV-Ca-Signature": signature,
                "X-ITOUCHTV-Ca-Timestamp": timestamp,
                "X-ITOUCHTV-CLIENT": "NEWS_APP",
                "X-ITOUCHTV-APP-VERSION": APP_VERSION,
            }
    return _Gdtv
_Gdtv = _load_gdtv()

# ---------------- 华视界（huashijie.py 原样适配，函数作用域隔离常量） ----------------
def _load_hua():
    HOST = "https://huashijie.tv"
    API = HOST + "/api.php/live/"
    HLS = "application/x-mpegURL"
    PAGE_SIZE = 200


    class _Huashijie(_Sub):
        SRC = "hua"
        def _json(self, endpoint, params=None):
            data = self.net.json(API + endpoint, {"params": params or {}, "timeout": 10000})
            if not isinstance(data, dict) or data.get("code") != 1 or not isinstance(data.get("list"), list):
                raise ValueError("華視界直播資料無法取得")
            return data

        def liveContent(self, url):
            cats = [c for c in self._json("get_category")["list"]
                    if c.get("web_playable") == 1]
            fetched = _parallel_map(lambda c: self._channels(c["cate_id"]), cats)
            groups = []
            for category, channels in zip(cats, fetched):
                if channels:
                    name = category["cate_name"]
                    groups.append({"name": "中國" if name == "中国/China" else name, "channel": channels})
            if not groups:
                raise ValueError("華視界目前沒有可用的公開直播")
            return groups

        def _channels(self, category):
            channels = []
            offset = 0
            while True:
                data = self._json("get_list", {
                    "cate_id": category, "limit": PAGE_SIZE, "offset": offset, "orderby": "sort",
                })
                items = data["list"]
                total = data.get("total")
                if type(total) is not int or total < 0 or (not items and offset < total):
                    raise ValueError("華視界直播分頁資料不完整")
                for item in items:
                    if item.get("web_playable") != 1:
                        continue
                    channel = self._channel(item)
                    if channel:
                        channels.append(channel)
                offset += len(items)
                if offset >= total:
                    return channels

        @staticmethod
        def _channel(item):
            urls = []
            seen = set()
            for line in item.get("live_url_list") or []:
                address = str(line.get("url") or "").strip()
                if address in seen:
                    continue
                try:
                    parsed = urlsplit(address)
                except ValueError:
                    continue
                if parsed.scheme not in ("http", "https") or not parsed.hostname:
                    continue
                seen.add(address)
                name = str(line.get("name") or "").replace("$", "＄").strip()
                urls.append(address + "$" + name if name else address)
            if not urls:
                return None
            logo = item.get("live_pic")
            return {
                "name": item["live_name"], "urls": urls, "format": HLS,
                "logo": urljoin(HOST + "/", logo) if logo else "",
                "header": {"Referer": f"{HOST}/index.php/live/play/id/{item['live_id']}.html"},
            }
    return _Huashijie
_Huashijie = _load_hua()


# ---------------- 央视频（yangshipin.js 最小等价移植） ----------------
class _Ysp(_Sub):
    SRC = "ysp"
    HOST = "https://www.yangshipin.cn"
    NAV_URL = "https://capi.yangshipin.cn/api/oms/pc/navigation/home_top_nav"
    PAGE_URL = "https://capi.yangshipin.cn/api/oms/pc/page/"
    EPG_URL = "https://api.cntv.cn/epg/getEpgInfoByChannelNew"
    APP_URL = "https://bkliveinfo.ysp.cctv.cn/"
    CDRM_URL = "https://liveinfo.ysp.cctv.cn/"
    UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36")
    PLATFORM = 4330403
    APP_VERSION = "V8.22.1035.3031"
    # 原 JS 自带 App 公开客户端材料（CDRM_MATERIAL），非个人账号凭据
    CDRM = {
        "guid": "c8a922f65847196e073ebca0000a7112",
        "session_hex": "009DF0A7B3CAEF867BF84AC4FAF092CCA3D302A8467C451604C53A0691DA6CA9DFE6C44FB39195BDBC5484AB5CDA4AC0DB336340F3294F8A1FA1F1A688D99328C6D4FA7BAE387B575E76439B81B8AF364AD54F14",
        "drm_material": "56D1C1BBAF51500D2E959BC35E8A5A8F58220FE19E0856911E03689E3D70F8A30FAF16F6B08F97C0F0A2BB34",
        "wrapping_key": "1f51d36b8cc8dc9f0842880c7486bab5",
        "output_mask": "842eed08f066e6ea48b4caa991ed6ff3",
    }
    EPG_IDS = {"CCTV5+": "cctv5plus", "CCTV16-HD": "cctv16", "CCTV9": "cctvjilu", "CCTV14": "cctvchild"}

    def init(self, extend=""):
        self.app_guid = secrets.token_hex(16)
        self.entries = {}

    # ---- 频道清单：protobuf 导航/页面，原 JS decodeNavigation/decodePage 等价 ----
    @staticmethod
    def _varint(buf, pos):
        value = shift = 0
        while pos < len(buf) and shift < 70:
            byte = buf[pos]; pos += 1
            value |= (byte & 127) << shift
            if byte < 128:
                return value, pos
            shift += 7
        raise ValueError("invalid protobuf varint")

    @classmethod
    def _fields(cls, buf):
        pos = 0
        while pos < len(buf):
            key, pos = cls._varint(buf, pos)
            field, wire = key // 8, key % 8
            if wire == 0:
                value, pos = cls._varint(buf, pos)
                yield field, value
            else:
                size = {1: 8, 5: 4}.get(wire)
                if size is None:
                    if wire != 2:
                        raise ValueError("unsupported protobuf wire")
                    size, pos = cls._varint(buf, pos)
                yield field, buf[pos:pos + size]
                pos += size

    @classmethod
    def _msg(cls, buf, repeated=()):
        out = {}
        for field, value in cls._fields(buf):
            if field in repeated:
                out.setdefault(field, []).append(value)
            else:
                out[field] = value
        return out

    @classmethod
    def _resp(cls, buf):
        m = cls._msg(buf)
        if m.get(1) != 200 or not isinstance(m.get(2), bytes):
            raise ValueError("invalid protobuf response")
        return m[2]

    @staticmethod
    def _text(v):
        return v.decode("utf-8") if isinstance(v, bytes) else ""

    def _catalog_bytes(self, url):
        r = self.net.req(url, {"buffer": 3, "timeout": 8000, "cookie": True, "headers": {
            "User-Agent": self.UA, "Referer": self.HOST + "/", "Origin": self.HOST,
            "Accept": "application/octet-stream", "app-platform": "pc",
            "app-version": "1.0.0", "platform": "109"}})
        if r.get("error") or not 200 <= (r.get("code") or 0) < 300:
            raise ValueError("央视频频道清单 HTTP " + str(r.get("code") or r.get("error")))
        return bytes(r["content"])

    def _fetch_channels(self):
        nav = self._catalog_bytes(self.NAV_URL + "?_=" + str(int(time.time() // 5)))
        feed = ""
        for field, value in self._fields(self._resp(nav)):
            if field != 2:
                continue
            ch = self._msg(value)
            if self._text(ch.get(4)) and (self._text(ch.get(1)) in ("电视", "電視") or ch.get(10) == 2):
                feed = self._text(ch.get(4)); break
        if not feed:
            raise ValueError("missing TV feed")
        page = self._catalog_bytes(self.PAGE_URL + quote(feed, safe="") + "?" + str(int(time.time() // 5)))
        channels, seen = [], set()
        for field, value in self._fields(self._resp(page)):
            if field != 2:
                continue
            mod = self._msg(value, repeated=(15,))
            if self._text(mod.get(2)) != "tvChannel":
                continue
            for raw in mod.get(15, []):
                c = self._msg(raw)
                ch = {"name": self._text(c.get(2)), "pid": self._text(c.get(4)),
                      "cnlid": self._text(c.get(6)), "logo": self._text(c.get(5)),
                      "type": self._text(c.get(11)), "vip": bool(c.get(7))}
                if ch["name"] and ch["pid"].isdigit() and ch["cnlid"].isdigit() and ch["pid"] not in seen:
                    seen.add(ch["pid"]); channels.append(ch)
        if len(channels) < 50:
            raise ValueError("incomplete channel list")
        return channels

    def liveContent(self, url):
        try:
            channels = self._fetch_channels()
        except Exception:
            channels = [dict(c) for c in YSP_SNAPSHOT]
        groups, number = {}, 0
        for ch in channels:
            number += 1
            gname = {"yangshi": "央视频道", "weishi": "卫视频道"}.get(ch.get("type"), "其他频道")
            defn = "shd" if ch.get("vip") else "fhd"
            item = {"name": ch["name"], "tvgName": ch["name"], "tvgId": ch["pid"],
                    "number": "%02d" % number, "logo": ch.get("logo") or "",
                    "format": "application/x-mpegURL", "ua": self.UA, "referer": self.HOST + "/",
                    "urls": [self.proxyUrl({"type": "auto", "pid": ch["pid"], "cnlid": ch["cnlid"],
                                            "defn": defn}) + "$自动",
                             self.proxyUrl({"type": "auto", "pid": ch["pid"], "cnlid": ch["cnlid"],
                                            "defn": defn, "quality": "high"}) + "$画质优先"]}
            epg = self.EPG_IDS.get(ch["name"]) or (
                "cctv" + ch["name"][4:] if re.fullmatch(r"CCTV\d{1,2}", ch["name"]) else "")
            if epg:
                item["epg"] = self.proxyUrl({"type": "epg", "id": epg}) + "&date={date}"
            groups.setdefault(gname, []).append(item)
        return [{"name": k, "channel": v} for k, v in groups.items()]

    # ---- TEA cKey：原 JS AppPlayerApi/CdrmPlayerApi 等价 ----
    @staticmethod
    def _checksum(data):
        v = 0
        for b in data:
            v = ((v * 131) + b) & 0x7FFFFFFF
        return v

    @staticmethod
    def _tea_block(block, key, decrypt=False):
        left, right = struct.unpack(">II", block)
        k = struct.unpack(">IIII", key)
        M = 0xFFFFFFFF
        if not decrypt:
            s = 0
            for _ in range(16):
                s = (s + 0x9E3779B9) & M
                left = (left + ((((right << 4) + k[0]) & M) ^ ((right + s) & M) ^ (((right >> 5) + k[1]) & M))) & M
                right = (right + ((((left << 4) + k[2]) & M) ^ ((left + s) & M) ^ (((left >> 5) + k[3]) & M))) & M
        else:
            s = (0x9E3779B9 * 16) & M
            for _ in range(16):
                right = (right - ((((left << 4) + k[2]) & M) ^ ((left + s) & M) ^ (((left >> 5) + k[3]) & M))) & M
                left = (left - ((((right << 4) + k[0]) & M) ^ ((right + s) & M) ^ (((right >> 5) + k[1]) & M))) & M
                s = (s - 0x9E3779B9) & M
        return struct.pack(">II", left, right)

    @classmethod
    def _tea_packet(cls, data, key):
        padding = (8 - ((len(data) + 10) % 8)) % 8
        plain = bytes([(secrets.token_bytes(1)[0] & 248) | padding]) + secrets.token_bytes(padding + 2) + data + bytes(7)
        prev_plain = prev_cipher = bytes(8)
        out = bytearray()
        for i in range(0, len(plain), 8):
            mixed = bytes(a ^ b for a, b in zip(plain[i:i+8], prev_cipher))
            cipher = bytes(a ^ b for a, b in zip(cls._tea_block(mixed, key), prev_plain))
            out += cipher; prev_plain, prev_cipher = mixed, cipher
        return bytes(out)

    @staticmethod
    def _pack(value):
        data = value.encode() if isinstance(value, str) else value
        return struct.pack(">H", len(data)) + data

    @classmethod
    def _app_ckey(cls, cnlid, guid):
        ts = int(time.time())
        guard = cls._pack(struct.pack(">I", ts) + cls._pack(guid[-5:]) + cls._pack("") + cls._pack("") + cls._pack("-1"))
        enc = cls._tea_packet(guard, bytes.fromhex("110dbec10c23e7d2e56a1cad6914ef1b")) + struct.pack(">I", cls._checksum(guard))
        mask = bytes.fromhex("b3c953a06913ad4d")
        guard_hex = bytes(b ^ mask[i % len(mask)] for i, b in enumerate(enc)).hex().upper()
        body = bytes.fromhex("0000004200000004000004d2") + struct.pack(">III", cls.PLATFORM, 0, ts)
        for v in ["dcgh", "_zj1A5Gh6QYcxWjIUGos2w==", cls.APP_VERSION, cnlid, guid]:
            body += cls._pack(v)
        body += struct.pack(">II", 1, 1)
        for v in [secrets.token_hex(4).upper(), "nil", "57eab0c4-2c58-44c6-8ae9-dd2757525dc5", "nil",
                  "v0.1.000", "com.cctv.yangshipin.app.iphone", str(cls.PLATFORM),
                  "ex_json_bus", "ex_json_vs", guard_hex]:
            body += cls._pack(v)
        packet = bytearray(cls._pack(body))
        packet[18:22] = struct.pack(">I", cls._checksum(bytes(packet)))
        enc = cls._tea_packet(bytes(packet), bytes.fromhex("59b2f7cf725ef43c34fdd7c123411ed3")) + struct.pack(">I", cls._checksum(bytes(packet)))
        mask = bytes.fromhex("842eed08f066e6ea48b4caa991ed6ff3")
        ckey = base64.b64encode(bytes(b ^ mask[i % len(mask)] for i, b in enumerate(enc))).decode()
        ckey = ckey.replace("+", "_").replace("/", "-").rstrip("=")
        return {"cKey": "--01" + ckey, "guid": guid, "fntick": str(ts),
                "flowid": secrets.token_hex(16).upper() + "_" + str(cls.PLATFORM)}

    @classmethod
    def _cdrm_material(cls):
        v = cls.CDRM
        encoded = bytes.fromhex(v["session_hex"]); cipher = encoded[:-4]
        wrapping = bytes.fromhex(v["wrapping_key"])
        plain = bytearray(); prev_plain = prev_cipher = bytes(8)
        for i in range(0, len(cipher), 8):
            block = cipher[i:i+8]
            mixed = cls._tea_block(bytes(a ^ b for a, b in zip(block, prev_plain)), wrapping, decrypt=True)
            plain += bytes(a ^ b for a, b in zip(mixed, prev_cipher))
            prev_plain, prev_cipher = mixed, block
        body = bytes(plain[(plain[0] & 7) + 3:-7])
        pos, fields = 2, []
        for _ in range(3):
            ln = struct.unpack(">H", body[pos:pos+2])[0]; pos += 2
            fields.append(body[pos:pos+ln]); pos += ln
        return fields[0], fields[1], fields[2][:16]

    @classmethod
    def _cdrm_ckey(cls, cnlid):
        v = cls.CDRM
        platform_b, package_b, key = cls._cdrm_material()
        ts = int(time.time())
        body = struct.pack(">II", 0x42, 3) + b"ming" + struct.pack(
            ">III", 4330303, cls._checksum(v["session_hex"].encode()), ts)
        for f in ["fcgo", "", "V8.25.1034.0169", cnlid, v["guid"]]:
            body += cls._pack(f)
        body += struct.pack(">IIII", 7, 0, 0, 0)
        pkg = "com.cctv.yangshipin.app.androidp"
        for f in [pkg, pkg, "C0764B5A", "", "C0764B5A", "", "", pkg, "", "01",
                  v["session_hex"][:8], "ckey.4.2.2.5", package_b, platform_b, "", v["drm_material"]]:
            body += cls._pack(f)
        packet = cls._pack(body)
        enc = cls._tea_packet(packet, key) + struct.pack(">I", cls._checksum(packet))
        mask = bytes.fromhex(v["output_mask"])
        ckey = base64.b64encode(bytes(b ^ mask[i % len(mask)] for i, b in enumerate(enc))).decode()
        return {"cKey": "--01" + ckey.replace("+", "_").replace("/", "-").rstrip("="),
                "guid": v["guid"], "fntick": str(ts)}

    def _app_params(self, pid, cnlid, defn):
        p = {"atime": "120", "livepid": pid, "cnlid": cnlid, "appVer": self.APP_VERSION,
             "app_version": "300090", "caplv": "1", "cmd": "2", "defn": defn, "device": "iPhone",
             "encryptVer": "4.2", "getpreviewinfo": "0", "hevclv": "0", "lang": "zh-Hans_CN",
             "livequeue": "0", "logintype": "1", "nettype": "1", "newnettype": "1",
             "newplatform": str(self.PLATFORM), "platform": str(self.PLATFORM), "sdtfrom": "v3021",
             "spacode": "23", "spaudio": "1", "spdemuxer": "6", "spdrm": "2", "spdynamicrange": "1",
             "spflv": "1", "spflvaudio": "1", "sphdrfps": "60", "sphttps": "1",
             "spvcode": base64.b64encode(b"H(30:1080,60:1080|30:1080,60:1080)").decode(),
             "spvideo": "4", "stream": "1", "system": "1", "sysver": "ios18.2.1",
             "uhd_flag": "0", "playbacktime": "0"}
        p.update(self._app_ckey(cnlid, self.app_guid))
        return p

    def _cdrm_params(self, pid, cnlid, defn):
        p = {"cmd": "2", "cnlid": cnlid, "livepid": pid, "stream": "3", "appVer": "V8.25.1034.0169",
             "encryptVer": "4.2", "defn": defn, "platform": "4330303", "sdtfrom": "v5028",
             "spwm": "2", "spacode": "23", "app_version": "305000", "hevclv": "26", "uhd_flag": "4",
             "sphttps": "0", "spdrm": "2", "spdynamicrange": "1", "spdemuxer": "14", "otype": "json",
             "defnsrc": "3", "caplv": "1", "vip_status": "0", "adjust": "1", "spflv": "1",
             "spflvaudio": "1", "sphdrfps": "60", "newnettype": "1", "pageId": "page_tv_500102",
             "refer_pageId": "none", "randnum": str(secrets.randbelow(10**9) / 10**9)}
        p.update(self._cdrm_ckey(cnlid))
        return p

    @staticmethod
    def _playable(url):
        if not isinstance(url, str):
            return False
        host = (urlsplit(url).hostname or "").lower()
        return urlsplit(url).scheme in ("http", "https") and any(
            host == s or host.endswith("." + s)
            for s in ("cctv.cn", "cctv.com", "cntv.cn", "cntv.com", "cctvpic.com", "citvc.com", "yangshipin.cn"))

    def _request_entry(self, endpoint, params):
        r = self.net.req(endpoint, {"params": params, "timeout": 10000, "cookie": True,
                                    "headers": {"User-Agent": "qqlive", "Accept": "application/json"}})
        if r.get("error") or not 200 <= (r.get("code") or 0) < 300:
            raise ValueError("央视频取址 HTTP " + str(r.get("code") or r.get("error")))
        value = json.loads(r["content"])
        if str(value.get("iretcode")) != "0":
            raise ValueError("央视频取址 iretcode=" + str(value.get("iretcode")))
        cands = [value.get("playurl")]
        backup = value.get("backurl_list") or value.get("backurlList") or value.get("backurl")
        if isinstance(backup, list):
            cands += [i.get("url") or i.get("playurl") if isinstance(i, dict) else i for i in backup]
        url = next((u for u in cands if self._playable(u)), "")
        if not url:
            raise ValueError("央视频取址无可用 HLS")
        ext = value.get("extended_param") or ""
        if isinstance(ext, str) and ext.startswith("&"):
            url += ext if "?" in url else "?" + ext[1:]
        headers = {"User-Agent": "qqlive", "Referer": "https://live.cctv.cn/"}
        if isinstance(value.get("http_header"), dict):
            headers.update({k: v for k, v in value["http_header"].items() if isinstance(v, str)})
        return {"url": url, "headers": headers,
                "formats": value.get("formats") if isinstance(value.get("formats"), list) else [],
                "defn": value.get("defn") or ""}

    @staticmethod
    def _height(fmt):
        label = str(fmt.get("defnrate") or "").upper()
        m = re.search(r"\b(\d{3,4})P\b", label)
        return int(m.group(1)) if m else {"4K": 2160, "8K": 4320}.get(label, 0)

    def _resolve(self, pid, cnlid, defn, quality):
        errors = []
        for source, endpoint, mk in (("app", self.APP_URL, self._app_params),
                                     ("cdrm", self.CDRM_URL, self._cdrm_params)):
            try:
                entry = self._request_entry(endpoint, mk(pid, cnlid, defn))
                if quality == "high" and entry["formats"]:
                    cands = [f for f in entry["formats"] if isinstance(f, dict)
                             and re.fullmatch(r"[a-z0-9_]{1,24}", str(f.get("fn") or ""))
                             and f.get("fn") != "audio" and self._height(f)]
                    if cands:
                        best = max(cands, key=self._height)
                        if best["fn"] != entry["defn"]:
                            entry = self._request_entry(endpoint, mk(pid, cnlid, best["fn"]))
                entry["source"] = source
                return entry
            except Exception as e:
                errors.append(source + ": " + str(e)[:120])
        raise ValueError("央视频所有取流路均失败（" + "；".join(errors) + "）")

    def _fetch(self, url, headers, buffer=0):
        opts = {"headers": headers, "timeout": 12000, "cookie": True}
        if buffer:
            opts["buffer"] = buffer
        r = self.net.req(url, opts)
        if r.get("error") or not 200 <= (r.get("code") or 0) < 300:
            raise ValueError("央视频播放资源 HTTP " + str(r.get("code") or r.get("error")))
        return r

    def proxy(self, params):
        try:
            kind = params.get("type")
            if kind == "epg":
                return self._epg(params.get("id", ""), params.get("date", ""))
            if kind in ("segment", "playlist") and params.get("url"):
                url = params["url"]
                if not self._playable(url):
                    return [400, "text/plain", "invalid playback URL"]
                headers = self.entries.get(params.get("gen", ""), {}).get(
                    "headers", {"User-Agent": "qqlive", "Referer": "https://live.cctv.cn/"})
                if kind == "segment":
                    r = self._fetch(url, headers, buffer=3)
                    ctype = next((v for k, v in (r.get("headers") or {}).items()
                                  if k.lower() == "content-type"), "video/mp2t")
                    return [200, ctype, bytes(r["content"])]
                text = self._fetch(url, headers)["content"]
                return [200, "application/x-mpegURL", self._rewrite(text, url, params.get("gen", ""))]
            pid, cnlid = str(params.get("pid") or ""), str(params.get("cnlid") or "")
            defn = params.get("defn") or "fhd"
            if not pid.isdigit() or not cnlid.isdigit() or defn not in ("fhd", "shd", "sfhd"):
                return [400, "text/plain", "invalid channel id"]
            entry = self._resolve(pid, cnlid, defn, params.get("quality") or "auto")
            gen = hashlib.md5((entry["url"] + str(time.time())).encode()).hexdigest()[:16]
            self.entries[gen] = entry
            if len(self.entries) > 32:
                self.entries.pop(next(iter(self.entries)))
            text = self._fetch(entry["url"], entry["headers"])["content"]
            if not isinstance(text, str) or not text.lstrip().startswith("#EXTM3U"):
                return [502, "text/plain", "央视频: invalid playlist"]
            if re.search(r"METHOD=SM4|enschema", text, re.I):
                return [501, "text/plain", "央视频: 不支持 SM4 授权型串流"]
            return [200, "application/x-mpegURL", self._rewrite(text, entry["url"], gen),
                    {"Cache-Control": "no-store"}]
        except Exception as e:
            return [502, "text/plain; charset=utf-8", "央视频: " + str(e)]

    def _rewrite(self, playlist, base, gen):
        out, variant = [], False
        for line in playlist.splitlines():
            s = line.strip()
            if s.startswith("#"):
                kind = "playlist" if re.match(r"#EXT-X-(MEDIA|I-FRAME-STREAM-INF|RENDITION-REPORT):", s) else "segment"
                line = re.sub(r'URI="([^"]+)"',
                              lambda m: 'URI="' + self.proxyUrl(
                                  {"type": kind, "url": urljoin(base, m.group(1)), "gen": gen}) + '"', line)
                variant = s.startswith("#EXT-X-STREAM-INF:")
            elif s:
                kind = "playlist" if variant or urlsplit(s).path.lower().endswith(".m3u8") else "segment"
                line = self.proxyUrl({"type": kind, "url": urljoin(base, s), "gen": gen})
                variant = False
            out.append(line)
        return "\n".join(out) + "\n"

    def _epg(self, cid, date):
        if not re.fullmatch(r"[a-z0-9]+", cid or "") or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date or ""):
            return [400, "text/plain", "invalid epg params"]
        def load():
            data = self.net.json(self.EPG_URL, {"params": {"c": cid, "serviceId": "tvcctv",
                                         "d": date.replace("-", "")}, "timeout": 8000, "cookie": True,
                                         "headers": {"Referer": "https://tv.cctv.com/", "User-Agent": self.UA}})
            rows = ((data.get("data") or {}).get(cid) or {}).get("list") or []
            items = []
            for row in rows:
                try:
                    fmt = lambda v: datetime.datetime.fromtimestamp(
                        int(v), datetime.timezone(datetime.timedelta(hours=8))).strftime("%H:%M:%S")
                    if row.get("title"):
                        items.append({"title": str(row["title"]).strip(),
                                      "start": fmt(row["startTime"]), "end": fmt(row["endTime"])})
                except Exception:
                    continue
            return json.dumps({"date": date, "epg_data": items}, ensure_ascii=False)
        try:
            return [200, "application/json",
                    self.net.cached("ysp-epg:" + cid + ":" + date, {"ttl": 3600000, "stale": False}, load)]
        except Exception as e:
            return [502, "text/plain", "央视频 EPG: " + str(e)]



# ---------------- 集成入口 ----------------
class Spider(BaseSpider):
    SOURCES = [("ysp", "央视频"), ("cctv", "央视官网"), ("gdtv", "广东广电"), ("hua", "华视界")]
    ua = BROWSER_UA
    subs = None
    channels_cache = {}

    def _ensure_net(self):
        net = getattr(self, "net", None)
        if net is None or not hasattr(net, "req"):
            try:
                self.net = _FallbackNet()
            except Exception:
                object.__setattr__(self, "net", _FallbackNet())

    def proxyUrl(self, params=None):
        # FongMi 宿主自带 proxyUrl 时优先用宿主的
        host_proxy = getattr(super(Spider, self), "proxyUrl", None)
        if callable(host_proxy):
            try:
                return host_proxy(params)
            except TypeError:
                return host_proxy()
        base = ""
        get_proxy = getattr(self, "getProxyUrl", None)
        if callable(get_proxy):
            try:
                base = str(get_proxy() or "")
            except Exception:
                base = ""
        if not base:
            base = "http://127.0.0.1:9978/proxy?do=py"
        if params:
            base += ("&" if "?" in base else "?") + urlencode(params)
        return base

    def localProxy(self, params):
        return self.proxy(params)

    def init(self, extend=""):
        self._ensure_net()
        try:
            host_ua = self.net.getUserAgent()
        except Exception:
            host_ua = ""
        self.ua = host_ua if isinstance(host_ua, str) and host_ua.startswith("Mozilla/") else BROWSER_UA
        self.subs = {"ysp": _Ysp(self), "cctv": _Cctv(self), "gdtv": _Gdtv(self), "hua": _Huashijie(self)}
        self.subs["ysp"].init("")
        self.subs["cctv"].init("")
        self.subs["gdtv"].init("")
        self.channels_cache = {}
        if isinstance(extend, str) and extend.strip().startswith("{"):
            try:
                self.extend = json.loads(extend)
            except Exception:
                self.extend = {}
        else:
            self.extend = {}

    def _ensure(self):
        self._ensure_net()
        if not self.subs:
            self.init("")

    def _source_groups(self, src, label):
        if src in self.channels_cache:
            return self.channels_cache[src]
        groups = [{"name": label + "·" + group["name"], "channel": group["channel"]}
                  for group in self.subs[src].liveContent("")]
        self.channels_cache[src] = groups
        return groups

    def liveContent(self, url=""):
        self._ensure()
        def load(item):
            src, label = item
            try:
                return self._source_groups(src, label), ""
            except Exception as e:
                return [], label + ": " + str(e)[:100]
        results = _parallel_map(load, self.SOURCES)
        groups = [g for gs, _ in results for g in gs]
        errors = [e for _, e in results if e]
        if not groups:
            raise ValueError("直播四合一全部来源失败（" + "；".join(errors) + "）")
        return groups

    def _channels(self, src=None):
        self._ensure()
        if src in dict(self.SOURCES):
            return self._source_groups(src, dict(self.SOURCES)[src])
        groups = []
        for s, label in self.SOURCES:
            try:
                groups += self._source_groups(s, label)
            except Exception:
                continue
        return groups

    @staticmethod
    def _vod_id(src_label, channel):
        raw = json.dumps({"g": src_label, "name": channel.get("name", ""),
                          "logo": channel.get("logo", ""), "urls": channel.get("urls", []),
                          "ua": channel.get("ua", ""), "referer": channel.get("referer", "")},
                         ensure_ascii=False)
        return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")

    def homeContent(self, filter=False):
        try:
            home_list = self._vod_list("ysp")[:30]
        except Exception:
            home_list = []
        return {"class": [{"type_id": s, "type_name": n} for s, n in self.SOURCES],
                "filters": {}, "list": home_list}

    def homeVideoContent(self):
        return {"list": self._vod_list(None)[:30]}

    def _vod_list(self, src):
        out, seen = [], set()
        for group in self._channels(src):
            for ch in group["channel"]:
                key = (ch.get("name", ""), tuple(ch.get("urls", [])))
                if key in seen:
                    continue
                seen.add(key)
                out.append({"vod_id": self._vod_id(group["name"], ch), "vod_name": ch.get("name", ""),
                            "vod_pic": ch.get("logo", ""), "vod_remarks": group["name"]})
        return out

    def categoryContent(self, tid, pg=1, filter=False, extend=""):
        items = self._vod_list(tid if tid in dict(self.SOURCES) else None)
        page, size = max(1, int(pg or 1)), 60
        total = len(items)
        return {"list": items[(page - 1) * size:page * size], "page": page,
                "pagecount": max(1, (total + size - 1) // size), "limit": size, "total": total}

    def detailContent(self, ids):
        if isinstance(ids, str):
            ids = [ids]
        out = []
        for vid in ids or []:
            data = json.loads(base64.urlsafe_b64decode(vid + "=" * (-len(vid) % 4)))
            lines = []
            for u in data.get("urls", []):
                url, _, name = str(u).partition("$")
                lines.append((name or "直播") + "$" + url)
            out.append({"vod_id": vid, "vod_name": data.get("name", ""), "vod_pic": data.get("logo", ""),
                        "vod_remarks": data.get("g", ""), "vod_play_from": data.get("g", "直播"),
                        "vod_play_url": "#".join(lines),
                        "vod_content": data.get("g", "") + " 直播频道"})
        return {"list": out}

    def searchContent(self, key, quick=False, pg="1"):
        key = (key or "").strip().lower()
        items = [v for v in self._vod_list(None) if key in v["vod_name"].lower()] if key else []
        return {"list": items, "page": int(pg or 1), "pagecount": 1, "limit": len(items), "total": len(items)}

    def _ysp_direct(self, pid, cnlid, defn="fhd", quality="auto"):
        # 映盒本地代理不可用时，央视频直接给取流直链+请求头，
        # 播放器带头请求播放列表与分片（本地已验证分片可取）。
        self._ensure()
        entry = self.subs["ysp"]._resolve(pid, cnlid, defn, quality)
        header = {str(k): str(v) for k, v in (entry.get("headers") or {}).items()}
        return {"parse": 0, "url": entry["url"], "header": header}

    def _cctv_via_ysp(self, channel_id):
        # 央视官网流是 CDRM 加密（映盒只有声音没画面），
        # 同频道改走央视频取流；映射不到再退回原流。
        alias = {"cctv5plus": "CCTV5+", "cctvjilu": "CCTV9",
                 "cctvchild": "CCTV14", "cctveurope": "CCTV4",
                 "cctvamerica": "CCTV4", "cctv16": "CCTV16-HD"}
        name = alias.get(channel_id, channel_id.upper())
        for ch in YSP_SNAPSHOT:
            if ch["name"].upper() == name:
                defn = "shd" if ch.get("vip") else "fhd"
                return self._ysp_direct(ch["pid"], ch["cnlid"], defn)
        raise ValueError("no ysp mapping for " + channel_id)

    def _hua_direct(self, name):
        # 央视频版权受限频道（CCTV5+/CCTV16 等 iretcode=5）改走华视界同名频道，
        # 华视界已在映盒实测可播；其 urls 带 $HD 后缀，播放时剥掉。
        name = (name or "").upper().replace("-HD", "")
        name = {"福建东南卫视": "东南卫视"}.get(name, name)
        for group in self._source_groups("hua", "华视界"):
            for ch in group["channel"]:
                if ch.get("name", "").upper() == name and ch.get("urls"):
                    url = str(ch["urls"][0]).partition("$")[0]
                    header = dict(ch.get("header") or {})
                    header.setdefault("User-Agent", self.ua)
                    return {"parse": 0, "url": url, "header": header}
        raise ValueError("no hua channel for " + name)

    def playerContent(self, flag, id, vipFlags=None):
        # 代理地址在播放时直接解析成直链，不依赖壳的本地代理服务。
        try:
            query = dict(parse_qsl(urlsplit(str(id)).query))
        except Exception:
            query = {}
        src = query.get("src")
        if src == "ysp" and query.get("type") == "auto":
            # 映盒播放器不带央视频直链所需的请求头，分片被拒（没声没画），
            # 优先走华视界同名频道（映盒实测可播），没有同名再退回央视频直链。
            for ch in YSP_SNAPSHOT:
                if ch["pid"] == query.get("pid") and ch["cnlid"] == query.get("cnlid"):
                    try:
                        return self._hua_direct(ch["name"])
                    except Exception:
                        pass
                    break
            try:
                return self._ysp_direct(query.get("pid", ""), query.get("cnlid", ""),
                                        query.get("defn") or "fhd",
                                        query.get("quality") or "auto")
            except Exception:
                pass
        if src == "cctv" and query.get("type") != "epg":
            hua_name = {"cctv5plus": "CCTV5+", "cctvjilu": "CCTV9",
                        "cctvchild": "CCTV14", "cctveurope": "CCTV4",
                        "cctvamerica": "CCTV4"}.get(query.get("id", ""),
                                                     query.get("id", "").upper())
            try:
                return self._hua_direct(hua_name)
            except Exception:
                pass
            try:
                return self._cctv_via_ysp(query.get("id", ""))
            except Exception:
                pass
        if src in ("cctv", "gdtv") and query.get("type") != "epg":
            # 广东广电取节点偶发失败时重试一次，避免直接退回不可用的本地代理地址
            for _ in range(2 if src == "gdtv" else 1):
                try:
                    result = self.proxy(query)
                    if result and result[0] in (301, 302, 303, 307, 308):
                        location = (result[3] or {}).get("Location", "")
                        if location:
                            return {"parse": 0, "url": location,
                                    "header": {"User-Agent": self.ua}}
                except Exception:
                    pass
        return {"parse": 0, "url": id, "header": {"User-Agent": self.ua}}

    def proxy(self, params):
        self._ensure()
        params = params or {}
        src = params.get("src")
        if src not in self.subs:
            src = "ysp" if params.get("pid") else "cctv" if str(params.get("id", "")).startswith("cctv") else "gdtv"
        sub = self.subs[src]
        if not hasattr(sub, "proxy"):
            return [404, "text/plain", "该来源无代理"]
        result = sub.proxy(params)
        if isinstance(result, list) and len(result) == 3:
            result = result + [{}]
        return result

    def manualVideoCheck(self):
        return False

    def isVideoFormat(self, url):
        return ".m3u8" in (url or "")

    def destroy(self):
        if self.subs and hasattr(self.subs.get("cctv"), "destroy"):
            self.subs["cctv"].destroy()
        self.channels_cache = {}
