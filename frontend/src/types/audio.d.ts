declare interface AudioQuality {
  duration: number
  sample_rate: number
  silence_percentage: number
  snr?: number
}

declare interface EvaluationData {
  target: string
  transcript: string
  score: number
  comment: string
  mistakes: Mistake[]
  pinyin_target: string[]
  pinyin_actual: string[]
  analysis: {
    duration: number
    text_similarity: number
    pronunciation_accuracy: number
    tone_accuracy: number
    mistakes_count: number
    audio_quality: AudioQuality
  }
  evaluation_time: number
  standard_audio?: string
  pinyin_audios?: Record<string, string>
  error?: string
}
