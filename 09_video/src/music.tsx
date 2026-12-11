// Background music: "Inspired" by Kevin MacLeod (incompetech.com), CC BY 4.0. The licence asks for the credit line below,
// which the end card shows. File: public/music/Inspired.mp3 (downloaded 2026-12-07 from incompetech.com).
import React from "react";
import {Audio, interpolate, staticFile} from "remotion";

const FILE = "music/Inspired.mp3";
const CREDIT = 'Music: "Inspired" Kevin MacLeod (incompetech.com) · Licensed under Creative Commons: By Attribution 4.0 · creativecommons.org/licenses/by/4.0/';

export const MUSIC = {
  credit: CREDIT,
  Track: ({total}: {total: number}) => (
    <Audio src={staticFile(FILE)} volume={(f: number) =>
      interpolate(f, [0, 20, total - 90, total], [0, 0.6, 0.6, 0], {extrapolateLeft: "clamp", extrapolateRight: "clamp"})} />
  ),
};
