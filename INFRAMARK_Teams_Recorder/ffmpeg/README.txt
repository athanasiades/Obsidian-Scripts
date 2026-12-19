FFmpeg 64-bit static Windows build from www.gyan.dev

Version: 2026-11-30-git-b26a28e9f1-full_build-www.gyan.dev

License: GPL v3

Source Code: https://github.com/FFmpeg/FFmpeg/commit/b26a28e9f1

External Assets
frei0r plugins:   https://www.gyan.dev/ffmpeg/builds/ffmpeg-frei0r-plugins
lensfun database: https://www.gyan.dev/ffmpeg/builds/ffmpeg-lensfun-db
whisper models:   https://huggingface.co/ggerganov/whisper.cpp/tree/main

git-full build configuration: 

ARCH                      x86 (generic)
big-endian                no
runtime cpu detection     yes
standalone assembly       yes
x86 assembler             nasm
MMX enabled               yes
MMXEXT enabled            yes
SSE enabled               yes
SSSE3 enabled             yes
AESNI enabled             yes
CLMUL enabled             yes
AVX enabled               yes
AVX2 enabled              yes
AVX-512 enabled           yes
AVX-512ICL enabled        yes
AVX-VNNI enabled          yes
XOP enabled               yes
FMA3 enabled              yes
FMA4 enabled              yes
i686 features enabled     yes
CMOV is fast              yes
EBX available             yes
6 registers available     yes
7 registers available     yes
debug symbols             yes
strip symbols             yes
optimize for size         no
optimizations             yes
static                    yes
shared                    no
network support           yes
threading support         pthreads
safe bitstream reader     yes
texi2html enabled         no
perl enabled              yes
pod2man enabled           yes
makeinfo enabled          yes
makeinfo supports HTML    yes
experimental features     yes
xmllint enabled           yes

External libraries:
avisynth                libgsm                  libsvtav1
bzlib                   libharfbuzz             libsvtjpegxs
cairo                   libilbc                 libtheora
chromaprint             libjxl                  libtwolame
frei0r                  liblc3                  libuavs3d
gmp                     liblcevc_dec            libvidstab
gnutls                  liblensfun              libvmaf
iconv                   libmodplug              libvo_amrwbenc
ladspa                  libmp3lame              libvorbis
lcms2                   libmysofa               libvpx
libaom                  liboapv                 libvvenc
libaribb24              libopencolorio          libwebp
libaribcaption          libopencore_amrnb       libx264
libass                  libopencore_amrwb       libx265
libastcenc              libopenjpeg             libxavs2
libbluray               libopenmpt              libxevd
libbs2b                 libopus                 libxeve
libcaca                 libplacebo              libxml2
libcdio                 libqrencode             libxvid
libcodec2               libquirc                libzimg
libcurl                 librabbitmq             libzmq
libdav1d                librav1e                libzvbi
libdavs2                librist                 lzma
libdvdnav               librubberband           mediafoundation
libdvdread              libshine                openal
libflite                libsnappy               sdl2
libfontconfig           libsoxr                 vapoursynth
libfreetype             libspeex                whisper
libfribidi              libsrt                  zlib
libgme                  libssh

External libraries providing hardware acceleration:
amf                     d3d12va                 nvdec
cuda                    dxva2                   nvenc
cuda_llvm               ffnvcodec               opencl
cuvid                   libmfx                  vaapi
d3d11va                 libvpl                  vulkan

Libraries:
avcodec                 avformat                swscale
avdevice                avutil
avfilter                swresample

Programs:
ffmpeg                  ffplay                  ffprobe

Enabled decoders:
aac                     flv                     pcm_u16be
aac_fixed               fmvc                    pcm_u16le
aac_latm                fourxm                  pcm_u24be
aasc                    fraps                   pcm_u24le
ac3                     frwu                    pcm_u32be
ac3_fixed               ftr                     pcm_u32le
acelp_kelvin            g2m                     pcm_u8
adpcm_4xm               g723_1                  pcm_vidc
adpcm_adx               g728                    pcx
adpcm_afc               g729                    pdv
adpcm_agm               gdv                     pfm
adpcm_aica              gem                     pgm
adpcm_argo              gif                     pgmyuv
adpcm_circus            gremlin_dpcm            pgssub
adpcm_ct                gsm                     pgx
adpcm_dtk               gsm_ms                  phm
adpcm_ea                h261                    photocd
adpcm_ea_maxis_xa       h263                    pictor
adpcm_ea_r1             h263i                   pixlet
adpcm_ea_r2             h263p                   pjs
adpcm_ea_r3             h264                    png
adpcm_ea_xas            h264_amf                ppm
adpcm_g722              h264_cuvid              prores
adpcm_g726              h264_qsv                prores_raw
adpcm_g726le            hap                     prosumer
adpcm_ima_acorn         hca                     psd
adpcm_ima_alp           hcom                    ptx
adpcm_ima_amv           hdr                     qcelp
adpcm_ima_apc           hevc                    qdm2
adpcm_ima_apm           hevc_amf                qdmc
adpcm_ima_citrix        hevc_cuvid              qdraw
adpcm_ima_cunning       hevc_qsv                qoa
adpcm_ima_dat4          hnm4_video              qoi
adpcm_ima_dk3           hq_hqa                  qpeg
adpcm_ima_dk4           hqx                     qtrle
adpcm_ima_ea_eacs       huffyuv                 r10k
adpcm_ima_ea_sead       hymt                    r210
adpcm_ima_escape        iac                     ra_144
adpcm_ima_hvqm2         idcin                   ra_288
adpcm_ima_hvqm4         idf                     ralf
adpcm_ima_iss           iff_ilbm                rasc
adpcm_ima_magix         ilbc                    rawvideo
adpcm_ima_moflex        imc                     realtext
adpcm_ima_mtf           imm4                    rka
adpcm_ima_oki           imm5                    rl2
adpcm_ima_pda           imm6                    roq
adpcm_ima_qt            indeo2                  roq_dpcm
adpcm_ima_rad           indeo3                  rpza
adpcm_ima_smjpeg        indeo4                  rscc
adpcm_ima_ssi           indeo5                  rtv1
adpcm_ima_wav           interplay_acm           rv10
adpcm_ima_ws            interplay_dpcm          rv20
adpcm_ima_xbox          interplay_video         rv30
adpcm_ms                ipu                     rv40
adpcm_mtaf              jacosub                 rv60
adpcm_n64               jpeg2000                rw2
adpcm_psx               jpegls                  s302m
adpcm_psxc              jv                      sami
adpcm_rhetorex          kgv1                    sanm
adpcm_sanyo             kmvc                    sbc
adpcm_sbpro_2           lagarith                scpr
adpcm_sbpro_3           lead                    screenpresso
adpcm_sbpro_4           libaom_av1              sdx2_dpcm
adpcm_swf               libaribb24              sga
adpcm_thp               libaribcaption          sgi
adpcm_thp_le            libastcenc              sgirle
adpcm_vima              libcodec2               sheervideo
adpcm_xa                libdav1d                shorten
adpcm_xmd               libdavs2                simbiosis_imx
adpcm_yamaha            libgsm                  sipr
adpcm_zork              libgsm_ms               siren
agm                     libilbc                 smackaud
ahx                     libjxl                  smacker
aic                     libjxl_anim             smc
alac                    liblc3                  smvjpeg
alias_pix               libopencore_amrnb       snow
als                     libopencore_amrwb       sol_dpcm
amrnb                   libopus                 sp5x
amrwb                   libspeex                speedhq
amv                     libsvtjpegxs            speex
anm                     libuavs3d               srgc
ansi                    libvorbis               srt
anull                   libvpx_vp8              ssa
apac                    libvpx_vp9              stl
ape                     libxevd                 subrip
apng                    libzvbi_teletext        subviewer
aptx                    loco                    subviewer1
aptx_hd                 lscr                    sunrast
apv                     m101                    svq1
arbc                    mace3                   svq3
argo                    mace6                   tak
ass                     magicyuv                targa
asv1                    mdec                    targa_y216
asv2                    media100                tdsc
atrac1                  metasound               text
atrac3                  microdvd                theora
atrac3al                mimic                   thp
atrac3p                 misc4                   tiertexseqvideo
atrac3pal               mjpeg                   tiff
atrac9                  mjpeg_cuvid             tmv
aura                    mjpeg_qsv               truehd
aura2                   mjpegb                  truemotion1
av1                     mlp                     truemotion2
av1_amf                 mmvideo                 truemotion2rt
av1_cuvid               mobiclip                truespeech
av1_qsv                 motionpixels            tscc
avrn                    movtext                 tscc2
avrp                    mp1                     tta
avs                     mp1float                twinvq
avui                    mp2                     txd
bethsoftvid             mp2float                ulti
bfi                     mp3                     utvideo
bink                    mp3adu                  v210
binkaudio_dct           mp3adufloat             v210x
binkaudio_rdft          mp3float                vb
bintext                 mp3on4                  vble
bitpacked               mp3on4float             vbn
bmp                     mpc7                    vc1
bmv_audio               mpc8                    vc1_cuvid
bmv_video               mpeg1_cuvid             vc1_qsv
bonk                    mpeg1video              vc1image
brender_pix             mpeg2_cuvid             vcr1
c93                     mpeg2_qsv               vmdaudio
cavs                    mpeg2video              vmdvideo
cbd2_dpcm               mpeg4                   vmix
ccaption                mpeg4_cuvid             vmnc
cdgraphics              mpegvideo               vnull
cdtoons                 mpl2                    vorbis
cdxl                    msa1                    vp3
cfhd                    mscc                    vp4
cinepak                 msmpeg4v1               vp5
clearvideo              msmpeg4v2               vp6
cljr                    msmpeg4v3               vp6a
cllc                    msnsiren                vp6f
comfortnoise            msp2                    vp7
cook                    msrle                   vp8
cpia                    mss1                    vp8_cuvid
cri                     mss2                    vp8_qsv
cscd                    msvideo1                vp9
cyuv                    mszh                    vp9_amf
dca                     mts2                    vp9_cuvid
dds                     mv30                    vp9_qsv
derf_dpcm               mvc1                    vplayer
dfa                     mvc2                    vqa
dfpwm                   mvdv                    vqc
dirac                   mvha                    vvc
dnxhd                   mwsc                    vvc_qsv
dolby_e                 mxpeg                   wady_dpcm
dpx                     nellymoser              wavarc
dsd_lsbf                notchlc                 wavpack
dsd_lsbf_planar         nuv                     wbmp
dsd_msbf                on2avc                  wcmv
dsd_msbf_planar         opus                    webp
dsicinaudio             osq                     webp_anim
dsicinvideo             paf_audio               webvtt
dss_sp                  paf_video               wmalossless
dst                     pam                     wmapro
dvaudio                 pbm                     wmav1
dvbsub                  pcm_alaw                wmav2
dvdsub                  pcm_bluray              wmavoice
dvvideo                 pcm_dvd                 wmv1
dxa                     pcm_dvda                wmv2
dxtory                  pcm_f16le               wmv3
dxv                     pcm_f24le               wmv3image
eac3                    pcm_f32be               wnv1
eacmv                   pcm_f32le               wrapped_avframe
eamad                   pcm_f64be               ws_snd1
eatgq                   pcm_f64le               xan_dpcm
eatgv                   pcm_lxf                 xan_wc3
eatqi                   pcm_mulaw               xan_wc4
eightbps                pcm_pamf                xbin
eightsvx_exp            pcm_s16be               xbm
eightsvx_fib            pcm_s16be_planar        xface
escape124               pcm_s16le               xl
escape130               pcm_s16le_planar        xma1
evrc                    pcm_s24be               xma2
exr                     pcm_s24daud             xpm
fastaudio               pcm_s24le               xsub
ffv1                    pcm_s24le_planar        xwd
ffvhuff                 pcm_s32be               y41p
ffwavesynth             pcm_s32le               ylc
fic                     pcm_s32le_planar        yop
fits                    pcm_s64be               yuv4
flac                    pcm_s64le               zero12v
flashsv                 pcm_s8                  zerocodec
flashsv2                pcm_s8_planar           zlib
flic                    pcm_sga                 zmbv

Enabled encoders:
a64multi                hevc_d3d12va            pcm_s32be
a64multi5               hevc_mf                 pcm_s32le
aac                     hevc_nvenc              pcm_s32le_planar
aac_mf                  hevc_qsv                pcm_s64be
ac3                     hevc_vaapi              pcm_s64le
ac3_fixed               hevc_vulkan             pcm_s8
ac3_mf                  huffyuv                 pcm_s8_planar
adpcm_adx               jpeg2000                pcm_u16be
adpcm_argo              jpegls                  pcm_u16le
adpcm_g722              libaom_av1              pcm_u24be
adpcm_g726              libastcenc              pcm_u24le
adpcm_g726le            libcodec2               pcm_u32be
adpcm_ima_alp           libgsm                  pcm_u32le
adpcm_ima_amv           libgsm_ms               pcm_u8
adpcm_ima_apm           libilbc                 pcm_vidc
adpcm_ima_qt            libjxl                  pcx
adpcm_ima_ssi           libjxl_anim             pdv
adpcm_ima_wav           liblc3                  pfm
adpcm_ima_ws            libmp3lame              pgm
adpcm_ms                liboapv                 pgmyuv
adpcm_swf               libopencore_amrnb       phm
adpcm_yamaha            libopenjpeg             png
alac                    libopus                 ppm
alias_pix               librav1e                prores
amv                     libshine                prores_aw
anull                   libspeex                prores_ks
apng                    libsvtav1               prores_ks_vulkan
aptx                    libsvtjpegxs            qoi
aptx_hd                 libtheora               qtrle
apv_vulkan              libtwolame              r10k
ass                     libvo_amrwbenc          r210
asv1                    libvorbis               ra_144
asv2                    libvpx_vp8              rawvideo
av1_amf                 libvpx_vp9              roq
av1_d3d12va             libvvenc                roq_dpcm
av1_mf                  libwebp                 rpza
av1_nvenc               libwebp_anim            rv10
av1_qsv                 libx264                 rv20
av1_vaapi               libx264rgb              s302m
av1_vulkan              libx265                 sbc
avrp                    libxavs2                sgi
avui                    libxeve                 smc
bitpacked               libxvid                 snow
bmp                     ljpeg                   speedhq
cfhd                    magicyuv                srt
cinepak                 mjpeg                   ssa
cljr                    mjpeg_qsv               subrip
comfortnoise            mjpeg_vaapi             sunrast
dca                     mlp                     svq1
dfpwm                   movtext                 targa
dnxhd                   mp2                     text
dpx                     mp2fixed                tiff
dsd_msbf                mp3_mf                  truehd
dvbsub                  mpeg1video              tta
dvdsub                  mpeg2_qsv               ttml
dvvideo                 mpeg2_vaapi             utvideo
dxv                     mpeg2video              v210
eac3                    mpeg4                   vbn
exr                     msmpeg4v2               vc2
ffv1                    msmpeg4v3               vnull
ffv1_vulkan             msrle                   vorbis
ffvhuff                 msvideo1                vp8_vaapi
fits                    nellymoser              vp9_qsv
flac                    opus                    vp9_vaapi
flashsv                 pam                     wavpack
flashsv2                pbm                     wbmp
flv                     pcm_alaw                webvtt
g723_1                  pcm_bluray              wmav1
gif                     pcm_dvd                 wmav2
h261                    pcm_f32be               wmv1
h263                    pcm_f32le               wmv2
h263p                   pcm_f64be               wrapped_avframe
h264_amf                pcm_f64le               xbm
h264_d3d12va            pcm_mulaw               xface
h264_mf                 pcm_s16be               xsub
h264_nvenc              pcm_s16be_planar        xwd
h264_qsv                pcm_s16le               y41p
h264_vaapi              pcm_s16le_planar        yuv4
h264_vulkan             pcm_s24be               zlib
hap                     pcm_s24daud             zmbv
hdr                     pcm_s24le
hevc_amf                pcm_s24le_planar

Enabled hwaccels:
apv_vulkan              hevc_nvdec              vc1_nvdec
av1_d3d11va             hevc_nvdec_cuarray      vc1_nvdec_cuarray
av1_d3d11va2            hevc_vaapi              vc1_vaapi
av1_d3d12va             hevc_vulkan             vp8_nvdec
av1_dxva2               mjpeg_nvdec             vp8_nvdec_cuarray
av1_nvdec               mjpeg_vaapi             vp8_vaapi
av1_nvdec_cuarray       mpeg1_nvdec             vp9_d3d11va
av1_vaapi               mpeg1_nvdec_cuarray     vp9_d3d11va2
av1_vulkan              mpeg2_d3d11va           vp9_d3d12va
dpx_vulkan              mpeg2_d3d11va2          vp9_dxva2
ffv1_vulkan             mpeg2_d3d12va           vp9_nvdec
h263_vaapi              mpeg2_dxva2             vp9_nvdec_cuarray
h264_d3d11va            mpeg2_nvdec             vp9_vaapi
h264_d3d11va2           mpeg2_nvdec_cuarray     vp9_vulkan
h264_d3d12va            mpeg2_vaapi             vvc_vaapi
h264_dxva2              mpeg4_nvdec             wmv3_d3d11va
h264_nvdec              mpeg4_nvdec_cuarray     wmv3_d3d11va2
h264_nvdec_cuarray      mpeg4_vaapi             wmv3_d3d12va
h264_vaapi              prores_raw_vulkan       wmv3_dxva2
h264_vulkan             prores_vulkan           wmv3_nvdec
hevc_d3d11va            vc1_d3d11va             wmv3_nvdec_cuarray
hevc_d3d11va2           vc1_d3d11va2            wmv3_vaapi
hevc_d3d12va            vc1_d3d12va
hevc_dxva2              vc1_dxva2

Enabled parsers:
aac                     dvdsub                  mpegaudio
aac_latm                evc                     mpegvideo
ac3                     ffv1                    opus
adx                     flac                    png
ahx                     ftr                     pnm
amr                     g723_1                  prores
apv                     g729                    prores_raw
av1                     gif                     qoi
avs2                    gsm                     rv34
avs3                    h261                    rw2
bmp                     h263                    sbc
cavsvideo               h264                    sipr
cook                    hdr                     tak
cri                     hevc                    vc1
dca                     ipu                     vorbis
dirac                   jpeg2000                vp3
dnxhd                   jpegxl                  vp8
dnxuc                   jpegxs                  vp9
dolby_e                 lcevc                   vvc
dpx                     misc4                   webp
dvaudio                 mjpeg                   xbm
dvbsub                  mlp                     xma
dvd_nav                 mpeg4video              xwd

Enabled demuxers:
aa                      iff                     pcm_f64le
aac                     ifv                     pcm_mulaw
aax                     ilbc                    pcm_s16be
ac3                     image2                  pcm_s16le
ac4                     image2_alias_pix        pcm_s24be
ace                     image2_brender_pix      pcm_s24le
acm                     image2pipe              pcm_s32be
act                     image_bmp_pipe          pcm_s32le
adf                     image_cri_pipe          pcm_s8
adp                     image_dds_pipe          pcm_u16be
ads                     image_dpx_pipe          pcm_u16le
adx                     image_exr_pipe          pcm_u24be
aea                     image_gem_pipe          pcm_u24le
afc                     image_gif_pipe          pcm_u32be
aiff                    image_hdr_pipe          pcm_u32le
aix                     image_j2k_pipe          pcm_u8
alp                     image_jpeg_pipe         pcm_vidc
amr                     image_jpegls_pipe       pdv
amrnb                   image_jpegxl_pipe       pjs
amrwb                   image_jpegxs_pipe       pmp
anm                     image_pam_pipe          pp_bnk
apac                    image_pbm_pipe          pva
apc                     image_pcx_pipe          pvf
ape                     image_pfm_pipe          qcp
apm                     image_pgm_pipe          qoa
apng                    image_pgmyuv_pipe       r3d
aptx                    image_pgx_pipe          rawvideo
aptx_hd                 image_phm_pipe          rcwt
apv                     image_photocd_pipe      realtext
aqtitle                 image_pictor_pipe       redspark
argo_asf                image_png_pipe          rka
argo_brp                image_ppm_pipe          rl2
argo_cvg                image_psd_pipe          rm
asf                     image_qdraw_pipe        roq
ass                     image_qoi_pipe          rpl
ast                     image_rw2_pipe          rsd
astc                    image_sgi_pipe          rso
au                      image_sunrast_pipe      rtp
av1                     image_svg_pipe          rtsp
avi                     image_tiff_pipe         s337m
avisynth                image_vbn_pipe          sacd
avr                     image_webp_pipe         sami
avs                     image_xbm_pipe          sap
avs2                    image_xpm_pipe          sbc
avs3                    image_xwd_pipe          sbg
bethsoftvid             imf                     scc
bfi                     ingenient               scd
bfstm                   ipmovie                 sdns
bink                    ipu                     sdp
binka                   ircam                   sdr2
bintext                 iss                     sds
bit                     iv8                     sdx
bitpacked               ivf                     segafilm
bmv                     ivr                     ser
boa                     jacosub                 sga
bonk                    jpeg_mpf                shorten
brstm                   jpegxl_anim             siff
c93                     jv                      simbiosis_imx
caf                     ktx                     sln
cavsvideo               kux                     smacker
cdg                     kvag                    smjpeg
cdxl                    laf                     smush
cine                    lc3                     sol
codec2                  lcevc                   sox
codec2raw               libgme                  spdif
concat                  libmodplug              srt
dash                    libopenmpt              stl
data                    live_flv                str
daud                    lmlm4                   subviewer
dcstr                   loas                    subviewer1
derf                    lrc                     sup
dfa                     luodat                  svag
dfpwm                   lvf                     svs
dhav                    lxf                     swf
dirac                   m4v                     tak
dnxhd                   matroska                tedcaptions
dsf                     mca                     thp
dsicin                  mcc                     threedostr
dss                     mgsts                   tiertexseq
dts                     microdvd                tmv
dtshd                   mjpeg                   truehd
dv                      mjpeg_2000              tta
dvbsub                  mlp                     tty
dvbtxt                  mlv                     txd
dvdvideo                mm                      ty
dxa                     mmf                     usm
ea                      mods                    v210
ea_cdata                moflex                  v210x
eac3                    mov                     vag
epaf                    mp3                     vapoursynth
evc                     mpc                     vc1
ffmetadata              mpc8                    vc1t
filmstrip               mpegps                  vividas
fits                    mpegts                  vivo
flac                    mpegtsraw               vmd
flic                    mpegvideo               vobsub
flv                     mpjpeg                  voc
fourxm                  mpl2                    vpk
frm                     mpsub                   vplayer
fsb                     msf                     vqf
fwse                    msnwc_tcp               vvc
g722                    msp                     w64
g723_1                  mtaf                    wady
g726                    mtv                     wav
g726le                  musx                    wavarc
g728                    mv                      wc3
g729                    mvi                     webm_dash_manifest
gdv                     mvr                     webp_anim
genh                    mxf                     webvtt
gif                     mxg                     wsaud
gsm                     nc                      wsd
gxf                     nistsphere              wsvqa
h261                    nsp                     wtv
h263                    nsv                     wv
h264                    nut                     wve
hca                     nuv                     xa
hcom                    obu                     xbin
hevc                    ogg                     xmd
hls                     oma                     xmv
hnm                     osq                     xvag
hxvs                    paf                     xwma
iamf                    pcm_alaw                yop
ico                     pcm_f32be               yuv4mpegpipe
idcin                   pcm_f32le
idf                     pcm_f64be

Enabled muxers:
a64                     h264                    pcm_s16le
ac3                     hash                    pcm_s24be
ac4                     hds                     pcm_s24le
adts                    hevc                    pcm_s32be
adx                     hls                     pcm_s32le
aea                     iamf                    pcm_s8
aiff                    ico                     pcm_u16be
alp                     ilbc                    pcm_u16le
amr                     image2                  pcm_u24be
amv                     image2pipe              pcm_u24le
apm                     ipod                    pcm_u32be
apng                    ircam                   pcm_u32le
aptx                    ismv                    pcm_u8
aptx_hd                 iterm2                  pcm_vidc
apv                     ivf                     pdv
argo_asf                jacosub                 psp
argo_cvg                jpeg_mpf                rawvideo
asf                     ktx                     rcwt
asf_stream              kvag                    rm
ass                     latm                    roq
ast                     lc3                     rso
astc                    lcevc                   rtp
au                      lrc                     rtp_mpegts
avi                     m4v                     rtsp
avif                    matroska                sap
avm2                    matroska_audio          sbc
avs2                    mcc                     scc
avs3                    md5                     segafilm
bit                     microdvd                segment
caf                     mjpeg                   smjpeg
cavsvideo               mkvtimestamp_v2         smoothstreaming
chromaprint             mlp                     sox
codec2                  mmf                     spdif
codec2raw               mov                     spx
crc                     mp2                     srt
dash                    mp3                     stream_segment
data                    mp4                     streamhash
daud                    mpeg1system             sup
dfpwm                   mpeg1vcd                swf
dirac                   mpeg1video              tee
dnxhd                   mpeg2dvd                tg2
dts                     mpeg2svcd               tgp
dv                      mpeg2video              truehd
eac3                    mpeg2vob                tta
evc                     mpegts                  ttml
f4v                     mpjpeg                  uncodedframecrc
ffmetadata              mxf                     vc1
fifo                    mxf_d10                 vc1t
filmstrip               mxf_opatom              voc
fits                    null                    vvc
flac                    nut                     w64
flv                     obu                     wav
framecrc                oga                     webm
framehash               ogg                     webm_chunk
framemd5                ogv                     webm_dash_manifest
g722                    oma                     webp
g723_1                  opus                    webvtt
g726                    pcm_alaw                whip
g726le                  pcm_f32be               wsaud
gif                     pcm_f32le               wtv
gsm                     pcm_f64be               wv
gxf                     pcm_f64le               yuv4mpegpipe
h261                    pcm_mulaw
h263                    pcm_s16be

Enabled protocols:
async                   httpproxy               rtmp
bluray                  https                   rtmpe
cache                   icecast                 rtmps
concat                  ipfs_gateway            rtmpt
concatf                 ipns_gateway            rtmpte
crypto                  libamqp                 rtmpts
data                    libcurl                 rtp
dtls                    librist                 shared
fd                      libsrt                  srtp
ffrtmpcrypt             libssh                  subfile
ffrtmphttp              libzmq                  tcp
file                    md5                     tee
ftp                     mmsh                    tls
gopher                  mmst                    udp
gophers                 pipe                    udplite
http                    prompeg                 windows_handle

Enabled filters:
a3dscope                deesser                 pan
aap                     deflate                 perlin
abench                  deflicker               perms
abitscope               deinterlace_d3d12       perspective
acompressor             deinterlace_qsv         phase
acontrast               deinterlace_vaapi       photosensitivity
acopy                   dejudder                pixdesctest
acrossfade              delogo                  pixelize
acrossover              denoise_vaapi           pixscope
acrusher                deshake                 pp7
acue                    deshake_opencl          premultiply
addroi                  despill                 premultiply_dynamic
adeclick                detelecine              prewitt
adeclip                 dialoguenhance          prewitt_opencl
adecorrelate            dilation                procamp_vaapi
adelay                  dilation_opencl         program_opencl
adenorm                 displace                pseudocolor
aderivative             doubleweave             psnr
adrawgraph              drawbox                 pullup
adrc                    drawbox_vaapi           qp
adynamicequalizer       drawgraph               qrencode
adynamicsmooth          drawgrid                qrencodesrc
aecho                   drawtext                quirc
aemphasis               drawvg                  random
aeval                   drmeter                 readeia608
aevalsrc                dynaudnorm              readvitc
aexciter                earwax                  realtime
afade                   ebur128                 remap
afdelaysrc              edgedetect              remap_opencl
afftdn                  elbg                    removegrain
afftfilt                entropy                 removelogo
afir                    epx                     repeatfields
afireqsrc               eq                      replaygain
afirsrc                 equalizer               reverse
aformat                 erosion                 rgbashift
afreqshift              erosion_opencl          rgbtestsrc
afwtdn                  estdif                  roberts
agate                   exposure                roberts_opencl
agraphmonitor           extractplanes           rotate
ahistogram              extrastereo             rubberband
aiir                    fade                    sab
aintegral               feedback                scale
ainterleave             fftdnoiz                scale2ref
alatency                fftfilt                 scale_cuda
alimiter                field                   scale_d3d11
allpass                 fieldhint               scale_d3d12
allrgb                  fieldmatch              scale_qsv
allyuv                  fieldorder              scale_vaapi
aloop                   fillborders             scale_vulkan
alphaextract            find_rect               scdet
alphamerge              firequalizer            scdet_vulkan
amerge                  flanger                 scharr
ametadata               flip_vulkan             scroll
amf_capture             flite                   segment
amix                    floodfill               select
amovie                  format                  selectivecolor
amplify                 fps                     sendcmd
amultiply               framepack               separatefields
anequalizer             framerate               setdar
anlmdn                  framestep               setfield
anlmf                   frc_amf                 setparams
anlms                   freezedetect            setpts
anoisesrc               freezeframes            setrange
anull                   frei0r                  setsar
anullsink               frei0r_src              settb
anullsrc                fruc_vulkan             sharpness_vaapi
apad                    fspp                    shear
aperms                  fsync                   showcqt
aphasemeter             gainmap                 showcwt
aphaser                 gblur                   showfreqs
aphaseshift             gblur_vulkan            showinfo
apsnr                   geq                     showpalette
apsyclip                gfxcapture              showspatial
apulsator               gradfun                 showspectrum
arealtime               gradients               showspectrumpic
aresample               graphmonitor            showvolume
areverse                grayworld               showwaves
arls                    greyedge                showwavespic
arnndn                  guided                  shuffleframes
asdr                    haas                    shufflepixels
asegment                haldclut                shuffleplanes
aselect                 haldclutsrc             sidechaincompress
asendcmd                hdcd                    sidechaingate
asetnsamples            headphone               sidedata
asetpts                 hflip                   sierpinski
asetrate                hflip_vulkan            signalstats
asettb                  highpass                signature
ashowinfo               highshelf               silencedetect
asidedata               hilbert                 silenceremove
asisdr                  histeq                  sinc
asoftclip               histogram               sine
aspectralstats          hqdn3d                  siti
asplit                  hqx                     smartblur
ass                     hstack                  smptebars
astats                  hstack_qsv              smptehdbars
astreamselect           hstack_vaapi            sobel
asubboost               hsvhold                 sobel_opencl
asubcut                 hsvkey                  sofalizer
asupercut               hue                     spectrumsynth
asuperpass              huesaturation           speechnorm
asuperstop              hwdownload              split
atadenoise              hwmap                   spp
atempo                  hwupload                sr_amf
atilt                   hwupload_cuda           ssim
atrim                   hysteresis              ssim360
avectorscope            iccdetect               stereo3d
avgblur                 iccgen                  stereotools
avgblur_opencl          identity                stereowiden
avgblur_vulkan          idet                    streamselect
avsynctest              il                      subtitles
axcorrelate             inflate                 super2xsai
azmq                    interlace               superequalizer
backgroundkey           interlace_vulkan        surround
bandpass                interleave              swaprect
bandreject              join                    swapuv
bass                    kerndeint               tblend
bbox                    kirsch                  telecine
bench                   ladspa                  testsrc
bilateral               lagfun                  testsrc2
bilateral_cuda          latency                 thistogram
biquad                  latticepal              threshold
bitplanenoise           lcevc                   thumbnail
blackdetect             lenscorrection          thumbnail_cuda
blackdetect_vulkan      lensfun                 tile
blackframe              libplacebo              tiltandshift
blend                   libplacebo_scene        tiltshelf
blend_vulkan            libvmaf                 tinterlace
blockdetect             life                    tlut2
blurdetect              limitdiff               tmedian
bm3d                    limiter                 tmidequalizer
boxblur                 loop                    tmix
boxblur_opencl          loudnorm                tonemap
bs2b                    lowpass                 tonemap_opencl
bwdif                   lowshelf                tonemap_vaapi
bwdif_cuda              lumakey                 tpad
bwdif_vulkan            lut                     transpose
cas                     lut1d                   transpose_cuda
ccrepack                lut2                    transpose_opencl
cellauto                lut3d                   transpose_vaapi
channelmap              lutrgb                  transpose_vulkan
channelsplit            lutyuv                  treble
chorus                  mandelbrot              tremolo
chromaber_vulkan        maskedclamp             trim
chromahold              maskedmax               unpremultiply
chromakey               maskedmerge             unsharp
chromakey_cuda          maskedmin               unsharp_opencl
chromanr                maskedthreshold         untile
chromashift             maskfun                 uspp
ciescope                mcdeint                 v360
codecview               mcompand                v360_vulkan
color                   median                  vaguedenoiser
color_vulkan            mergeplanes             varblur
colorbalance            mestimate               vectorscope
colorchannelmixer       mestimate_d3d12         vflip
colorchart              metadata                vflip_vulkan
colorcontrast           midequalizer            vfrdet
colorcorrect            minterpolate            vibrance
colordetect             mix                     vibrato
colorhold               monochrome              vidstabdetect
colorize                morpho                  vidstabtransform
colorkey                movie                   vif
colorkey_opencl         mpdecimate              vignette
colorlevels             mptestsrc               virtualbass
colormap                msad                    vmafmotion
colormatrix             multiply                volume
colorspace              negate                  volumedetect
colorspace_cuda         nlmeans                 vpp_amf
colorspectrum           nlmeans_opencl          vpp_qsv
colortemperature        nlmeans_vulkan          vqe_amf
compand                 nnedi                   vstack
compensationdelay       noformat                vstack_qsv
concat                  noise                   vstack_vaapi
convolution             normalize               w3fdif
convolution_opencl      null                    waveform
convolve                nullsink                weave
copy                    nullsrc                 whisper
corr                    ocio                    xbr
cover_rect              openclsrc               xcorrelate
crop                    oscilloscope            xfade
cropdetect              overlay                 xfade_opencl
crossfeed               overlay_cuda            xfade_vulkan
crystalizer             overlay_opencl          xmedian
cue                     overlay_qsv             xpsnr
curves                  overlay_vaapi           xstack
datascope               overlay_vulkan          xstack_qsv
dblur                   owdenoise               xstack_vaapi
dcshift                 pad                     yadif
dctdnoiz                pad_cuda                yadif_cuda
ddagrab                 pad_opencl              yaepblur
deband                  pad_vaapi               yuvtestsrc
deblock                 pal100bars              zmq
decimate                pal75bars               zoneplate
deconvolve              palettegen              zoompan
dedot                   paletteuse              zscale

Enabled bsfs:
aac_adtstoasc           h264_mp4toannexb        pgs_frame_merge
ahx_to_mp2              h264_redundant_pps      prores_metadata
apv_metadata            hapqa_extract           remove_extradata
av1_frame_merge         hevc_metadata           setts
av1_frame_split         hevc_mp4toannexb        showinfo
av1_metadata            imx_dump_header         side_data
chomp                   jpegapp                 smpte436m_to_eia608
dca_core                lcevc_merge             text2movsub
dovi_rpu                lcevc_metadata          trace_headers
dovi_split              media100_to_mjpegb      trim
dts2pts                 mjpeg2jpeg              truehd_core
dump_extradata          mjpega_dump_header      vp9_metadata
dv_error_marker         mov2textsub             vp9_raw_reorder
eac3_core               mpeg2_metadata          vp9_superframe
eia608_to_smpte436m     mpeg4_unpack_bframes    vp9_superframe_split
evc_frame_merge         noise                   vvc_metadata
extract_extradata       null                    vvc_mp4toannexb
filter_units            opus_metadata
h264_metadata           pcm_rechunk

Enabled indevs:
dshow                   lavfi                   openal
gdigrab                 libcdio                 vfwcap

Enabled outdevs:
caca

git-full external libraries' versions: 

amf-headers         1.5.3-1
aom                 v3.15.3-295-g5381b9a7a6
aribb24             v1.0.3-5-g5e9be27
astc-encoder        5.7.1-174-g20004bb
avisynth+           v3.7.6-115-g3207eaac
cairo               1.18.6-13-g2b02ee86b
chromaprint         1.6.2-1
codec2              1.2.0-108-g310777b1
curl                rc-8_24_0-2-45-gfccb17ebfa
dav1d               1.5.5-50-g114adddf
davs2               1.7-1-gb41cf11
dvdnav              7.0.0-18-g8147ccd
dvdread             7.1.1-125-g0f30df5
ffnvcodec           n13.1.15.0-4-gf205307
flite               v2.2-55-g6c9f20d
freetype            VER-2-15-0-40-g68db2bb4
frei0r              v1.5-502-gc6a38df
fribidi             v1.0.18
game-music-emu      0.6.3-288-ge855c27
gsm                 1.0.24-1
harfbuzz            15.2.0-210-gce1c798f
ladspa-sdk          1.17-2
lame                4.0-1
lc3                 v1.1.3-11-gf9c127f
lcms2               2.20-1
lensfun             v0.3.2-3457-g37238fce
libaribcaption      v1.0.0-202-g1072b48
libass              0.17.5-29-g841c525
libbluray           1.5.1-13-g859c0cf7
libbs2b             3.1.0
libcaca             0.99.beta20-8
libcdio-paranoia    10.2+2.0.2-2
libilbc             v3.0.4-346-g6adb26d4a4
libjxl              v0.13-snapshot-8-g12e4bf40
liblcevc-dec        4.3.1
libmodplug          0.8.9.2-1
libmysofa           v1.3.1-79-g648eed0
libopencolorio      v1.0.8-961-g22dd9c4f
libplacebo          v7.387.0-182-gb00dabde
librabbitmq         v0.18.1-3-g8876dcb
librist             v0.2.20-18-ga911bee
libsoxr             0.1.3
libssh              0.12.2-2
libvo-amrwbenc      v0.1.3-7-g884dd24
libvpl              v2.17.0-3-gec718e8
libwebp             v1.6.0-429-gd7bc35d
openal-soft         84807ada74
openapv             v1.1.3.0-3-g3f02913
opencl-headers      v2026.05.29-11-g82f6031
opencl-loader       v2026.05.29-9-gd0be526
opencore-amr        0.1.6-1
openjpeg2           2.5.4-2
openmpt             libopenmpt-0.2.6774-beta20-11284-g8647d889
opus                v1.6.1-111-gba1d664c
qrencode            v4.0.0-rc3-102-g715e29f
quirc               v1.2-14-gf2e4271
rav1e               p20250624-8-g31435de
rubberband          v4.0.0-2-ge4296ac
SDL                 release-3.4.0-2055-g3b9070fc1
shine               3.1.1-80-g341f639
snappy              1.3.1-1
speex               Speex-1.2.1-58-g09b569d
srt                 v1.5.7-31-g0091bfc6
SVT-AV1             v4.3.1-3-gad875ab77
SVT-JPEG-XS         v0.10.0-46-g2e8186a
theora              v1.2.0alpha1-224-g28fd5ec
twolame             0.4.0-3
uavs3d              1.2
vaapi               2.11.0.pre1-281-gf052e984
vapoursynth         R82-8-g21ffd37f
vidstab             v1.1.0-291-ge2445c4
vmaf                v3.2.1-75-gcf677ba
vorbis              v1.3.7-37-g1b75110b
vpx                 v1.17.0-117-g351a0abb3
vulkan-headers      v1.4.369
vvenc               v1.14.0-900-g52b03b8
whisper             v1.9.6-181-g79b11911
x264                0.165.3223
x265                4.3-204-gdb7af2a0
xavs2               1.4
xevd                v0.8.0
xeve                v0.7.1
xvidcore            1.3.7-5
zeromq              4.3.5-5
zimg                release-3.0.6-254-g9806db4
zvbi                v0.2.46

