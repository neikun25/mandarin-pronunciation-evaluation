export interface EvaluationResult {
  target: string
  transcript: string
  score: number
  comment: string
  mistakes: Mistake[]
  pinyin_target: string[]
  pinyin_actual: string[]
  analysis: Analysis
  evaluation_time: number
  standard_audio?: string
  error?: string
}

export interface Mistake {
  index: number
  char: string
  expected: string
  actual: string
}

export interface Analysis {
  duration: number
  text_similarity: number
  pronunciation_accuracy: number
  tone_accuracy: number
  mistakes_count: number
  audio_quality: AudioQuality
}

export interface AudioQuality {
  snr: number
  silence_percentage: number
  sample_rate: number
  duration: number
  error?: string
}
