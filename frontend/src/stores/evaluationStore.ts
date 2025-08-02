import { defineStore } from 'pinia'
import { ref } from 'vue'
import axios from 'axios'

interface Mistake {
  char: string
  expected: string
  actual: string
}

interface AudioQuality {
  noise_level?: number
  sample_rate?: number
  bit_depth?: number
  channels?: number
  signal_to_noise_ratio?: number
  silence_percentage?: number
  duration?: number
}

interface EvaluationData {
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

export const useEvaluationStore = defineStore('evaluation', () => {
  const targetText = ref('我爱学习普通话')
  const evaluationData = ref<EvaluationData | null>(null)
  const isLoading = ref(false)
  const error = ref<string | null>(null)
  const isRecording = ref(false)
  const recordingTime = ref(0)
  const audioBlob = ref<Blob | null>(null)
  const audioUrl = ref<string>('')
  const standardAudioUrl = ref<string>('')
  const maxVolume = ref(0)
  const currentVolume = ref(0)
  const hasMicPermission = ref(false)

  const setTargetText = (text: string) => {
    targetText.value = text
  }

  const checkMicrophonePermission = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.getTracks().forEach(track => track.stop())
      hasMicPermission.value = true
    } catch (err) {
      hasMicPermission.value = false
      console.error('麦克风权限被拒绝:', err)
    }
  }

  const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '';

  const generateStandardAudio = async (text: string) => {
    try {
      const response = await axios.post(`${API_BASE_URL}/api/generate_audio`, {
        text
      }, {
        headers: {
          'Content-Type': 'application/json'
        }
      });

      if (!response.data.audio_data) {
        throw new Error(response.data.error || '音频生成失败');
      }

      const binaryString = atob(response.data.audio_data);
      const bytes = new Uint8Array(binaryString.length);
      for (let i = 0; i < binaryString.length; i++) {
        bytes[i] = binaryString.charCodeAt(i);
      }

      const blob = new Blob([bytes], { type: 'audio/mp3' });
      const url = URL.createObjectURL(blob);

      standardAudioUrl.value = url;
      return url;
    } catch (err) {
      console.error('生成标准发音失败:', err);
      throw new Error('无法生成标准发音: ' + (err instanceof Error ? err.message : String(err)));
    }
  };

  /**
   * 评估音频质量
   * @param audioBlob 音频Blob对象
   * @returns 音频质量分析结果
   */
  const analyzeAudioQuality = async (audioBlob: Blob): Promise<AudioQuality> => {
    try {
      const audioContext = new AudioContext();
      const arrayBuffer = await audioBlob.arrayBuffer();
      const buffer = await audioContext.decodeAudioData(arrayBuffer);

      const silentThreshold = 0.01;
      let silentSamples = 0;
      const channelData = buffer.getChannelData(0);

      for (let i = 0; i < channelData.length; i++) {
        if (Math.abs(channelData[i]) < silentThreshold) {
          silentSamples++;
        }
      }

      const silencePercentage = (silentSamples / channelData.length) * 100;

      return {
        sample_rate: buffer.sampleRate,
        duration: buffer.duration,
        silence_percentage: silencePercentage
      };
    } catch (err) {
      console.error('音频分析失败:', err);
      return {
        sample_rate: 0,
        duration: 0,
        silence_percentage: 100
      };
    }
  };

  /**
   * 评估用户录音
   * @param audioBlob 录音Blob对象
   * @param targetText 目标文本
   * @returns 评估结果
   */
  const evaluateAudio = async (audioBlob: Blob, targetText: string) => {
    isLoading.value = true;
    error.value = null;
    evaluationData.value = null;

    try {
      // 1. 音频质量预检查
      const qualityAnalysis = await analyzeAudioQuality(audioBlob);

      if (qualityAnalysis.silence_percentage && qualityAnalysis.silence_percentage > 90) {
        error.value = '录音质量差（静音部分过多）';
        evaluationData.value = {
          target: targetText,
          transcript: "(音频质量差)",
          score: 0,
          comment: "检测到音频质量不佳，请重新录制",
          mistakes: [],
          pinyin_target: [],
          pinyin_actual: [],
          analysis: {
            duration: qualityAnalysis.duration || 0,
            text_similarity: 0,
            pronunciation_accuracy: 0,
            tone_accuracy: 0,
            mistakes_count: 0,
            audio_quality: qualityAnalysis
          },
          evaluation_time: 0
        };
        return null;
      }

      // 2. 发送到服务器评估
      const formData = new FormData();
      formData.append('audio', audioBlob, 'recording.webm');
      formData.append('target', targetText);

      console.log('正在发送评估请求...');
      const response = await axios.post(`${API_BASE_URL}/api/evaluate`, formData, {
        headers: {
          'Content-Type': 'multipart/form-data',
          'Accept': 'application/json'
        },
        timeout: 30000 // 30秒超时
      });

      console.log('评估响应:', response.data);

      // 3. 处理响应数据
      if (response.data.error) {
        throw new Error(response.data.error);
      }

      evaluationData.value = {
        ...response.data,
        analysis: {
          ...response.data.analysis,
          audio_quality: {
            ...(response.data.analysis?.audio_quality || {}),
            ...qualityAnalysis // 合并本地分析的音频质量数据
          }
        }
      };

      return evaluationData.value;
    } catch (err) {
      console.error('评估请求失败:', err);
      error.value = '评估失败: ' + (err instanceof Error ? err.message : String(err));

      // 创建错误响应数据
      evaluationData.value = {
        target: targetText,
        transcript: "(评估失败)",
        score: 0,
        comment: "评估过程中出现错误",
        mistakes: [],
        pinyin_target: [],
        pinyin_actual: [],
        analysis: {
          duration: 0,
          text_similarity: 0,
          pronunciation_accuracy: 0,
          tone_accuracy: 0,
          mistakes_count: 0,
          audio_quality: {}
        },
        evaluation_time: 0,
        error: error.value
      };

      throw err;
    } finally {
      isLoading.value = false;
    }
  };

  const setLoading = (loading: boolean) => {
    isLoading.value = loading;
  }

  const setResult = (result: EvaluationData) => {
    evaluationData.value = result;
    error.value = null;
  }

  const setError = (err: string | null) => {
    error.value = err;
  }

  return {
    targetText,
    setTargetText,
    evaluationData,
    isLoading,
    error,
    isRecording,
    recordingTime,
    audioBlob,
    audioUrl,
    standardAudioUrl,
    maxVolume,
    currentVolume,
    hasMicPermission,
    setLoading,
    setResult,
    setError,
    checkMicrophonePermission,
    generateStandardAudio,
    evaluateAudio,
    analyzeAudioQuality
  }
})
