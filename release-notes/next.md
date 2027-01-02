Added
- Multi-body CXD90014 3-stage hardware 3D LUT engine merged into main (verified on A6000 3.21; community-tested working on A6300 2.01, A6500 1.06, A7 3.20, A5100 3.10, A5000 1.10).
- All 17 built-in B&W film stocks upgraded to hardware 96-knot H&D curves + 3x3 optical Wratten channel-mixer matrices with full RAW+JPEG support.
- On-camera LUT strength slider (10%..100% in 10% steps) blending all 3 hardware ISP stages in real time.
- Instant Before / After compare toggle (AEL, or PLAY on bodies without AEL such as A5000 / A5100).

Changed
- Restored the 7 Sony Picture Profiles from upstream (Movie, Still, Cine1, Cine2, Cine3, Cine4, ITU709(800%)) on the recipe list and GAMMA chip.
- Built-in calibrated Sony A6000 STILL & chroma_t2 curves restored as defaults in the online .cube -> .RLT converter and Python CLI tools.
- A5000 / A5100 key ergonomics: red MOVIE (REC) button toggles Fuji Roll <-> Chips (for STRENGTH / WB / EV) on bodies without Fn, and PLAY toggles Before/After compare.
