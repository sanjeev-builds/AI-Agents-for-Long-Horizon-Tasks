import { layout } from './graph';
self.onmessage = ({ data }: MessageEvent<Parameters<typeof layout>>) => self.postMessage(layout(...data));
