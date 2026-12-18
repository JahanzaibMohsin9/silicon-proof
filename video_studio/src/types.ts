export interface CaptionSegment {
  id: string;
  startSec: number;
  endSec: number;
  text: string;
}

export interface BenchmarkBar {
  label: string;
  sublabel: string;
  value: number; // e.g. recall percentage 0-100
  f1: number;
  cites: string;
  highlight?: boolean;
  zeroFail?: boolean;
}

export interface FilmProps {
  totalCorpusPages: number;
  u5Pages: number;
  u5TokensLabel: string;
  totalRuns: number;
  fullU5Supported: string;
  fullU5F1: string;
  fullU5Prec: string;
  fullU5ExactDec: string;
  bestRetrievalLabel: string;
  bestRetrievalU5Supported: string;
  bestRetrievalU5F1: string;
  bars: BenchmarkBar[];
  captions: CaptionSegment[];
  hasAudio?: boolean;
}
