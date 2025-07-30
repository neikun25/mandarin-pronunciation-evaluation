import whisper
from pydub import AudioSegment
from pypinyin import lazy_pinyin, Style
import difflib
import os
import uuid
import logging
import time
from typing import Dict, List, Tuple, Any, Optional
import re
import numpy as np
from scipy.io import wavfile
from scipy import signal
from dataclasses import dataclass
from zhconv import convert
import torch
import hashlib
import threading

# 设置日志
logger = logging.getLogger(__name__)

# 全局模型实例（延迟加载）
model = None
model_lock = threading.Lock()

def load_model():
    """延迟加载模型"""
    global model
    if model is None:
        with model_lock:
            if model is None:
                try:
                    logger.info("正在加载Whisper模型...")
                    start_time = time.time()
                    model = whisper.load_model("base")
                    # 使用FP16加速
                    if torch.cuda.is_available():
                        model = model.half().cuda()
                    logger.info(f"Whisper模型加载成功，耗时{time.time()-start_time:.2f}秒")
                except Exception as e:
                    logger.error(f"Whisper模型加载失败: {e}")
                    model = None

# 启动后台线程加载模型
threading.Thread(target=load_model).start()

@dataclass
class EvaluationResult:
    target: str
    transcript: str
    score: int
    comment: str
    mistakes: List[Dict]
    pinyin_target: List[str]
    pinyin_actual: List[str]
    analysis: Dict
    evaluation_time: float
    error: Optional[str] = None

def convert_to_wav(audio_path: str) -> str:
    """将音频文件转换为WAV格式"""
    try:
        # 检查缓存
        file_hash = hashlib.md5(open(audio_path, 'rb').read()).hexdigest()
        cache_path = f"cache/{file_hash}.wav"
        
        if os.path.exists(cache_path):
            return cache_path
        
        if audio_path.endswith('.wav'):
            return audio_path
        
        wav_path = f"{os.path.splitext(audio_path)[0]}_{uuid.uuid4().hex}.wav"
        audio = AudioSegment.from_file(audio_path)
        
        # 标准化音频参数
        audio = audio.set_frame_rate(16000)  # 16kHz采样率
        audio = audio.set_channels(1)        # 单声道
        audio = audio.set_sample_width(2)    # 16位
        
        # 音量标准化
        if audio.max_dBFS < -30:
            audio = audio + ((-20) - audio.max_dBFS)
        
        audio.export(wav_path, format="wav")
        
        # 保存到缓存
        os.makedirs("cache", exist_ok=True)
        audio.export(cache_path, format="wav")
        
        logger.info(f"音频转换成功: {wav_path}")
        return wav_path
    except Exception as e:
        logger.error(f"音频转换失败: {e}")
        raise

def transcribe(audio_path: str) -> str:
    """使用Whisper进行语音识别"""
    try:
        if model is None:
            load_model()  # 确保模型已加载
            if model is None:
                raise Exception("Whisper模型未加载")
        
        start_time = time.time()
        
        # 使用FP16和更快的配置
        result = model.transcribe(
            audio_path, 
            language='zh',
            task='transcribe',
            temperature=0,
            best_of=1,
            beam_size=3,  # 较小的beam size加速处理
            patience=1,
            suppress_tokens="-1",
            fp16=torch.cuda.is_available()  # 使用FP16加速
        )
        
        transcript = result['text'].strip()
        # 将识别结果转换为简体中文
        transcript = convert(transcript, 'zh-cn')
        duration = time.time() - start_time
        
        logger.info(f"语音识别完成 ({duration:.2f}s): '{transcript}'")
        return transcript
    except Exception as e:
        logger.error(f"语音识别失败: {e}")
        return ""

def clean_text(text: str) -> str:
    """清理文本，移除标点符号和多余空格，并转换为简体中文"""
    if not text:
        return ""
    
    # 转换为简体中文
    simplified = convert(text, 'zh-cn')
    # 移除标点符号和特殊字符
    cleaned = re.sub(r'[^\u4e00-\u9fff\w\s]', '', simplified)
    # 移除多余空格
    cleaned = ' '.join(cleaned.split())
    return cleaned

def analyze_audio_quality(audio_path: str) -> Dict:
    """分析音频质量"""
    try:
        sample_rate, audio_data = wavfile.read(audio_path)
        
        # 改进的静音检测
        if len(audio_data) == 0:
            return {"error": "空音频文件"}
            
        # 标准化音频数据
        if audio_data.dtype != np.float32:
            audio_data = audio_data.astype(np.float32) / np.iinfo(audio_data.dtype).max
        
        # 调整静音检测参数
        silence_threshold = 0.02
        window_size = int(sample_rate * 0.1)  # 100ms窗口
        
        # 使用滑动窗口计算RMS
        squares = np.power(audio_data, 2)
        window = np.ones(window_size) / window_size
        rms = np.sqrt(np.convolve(squares, window, 'valid'))
        
        is_silent = rms < silence_threshold
        silence_percentage = float(np.mean(is_silent) * 100)  # 转换为Python float
        
        return {
            "snr": float(10 * np.log10(np.mean(squares) / (np.var(audio_data) + 1e-10))),
            "silence_percentage": silence_percentage,
            "sample_rate": int(sample_rate),
            "duration": float(len(audio_data) / sample_rate)
        }
    except Exception as e:
        logger.error(f"音频质量分析失败: {str(e)}")
        return {"error": str(e)}

def compare_pinyin(target: str, actual: str) -> Tuple[float, List[Dict], List[str], List[str]]:
    """比较拼音发音准确性"""
    try:
        # 清理文本并确保简体中文
        target_clean = clean_text(target)
        actual_clean = clean_text(actual)
        
        if not target_clean:
            return 0.0, [], [], []
        
        # 获取拼音，处理空结果
        t_py = lazy_pinyin(target_clean, style=Style.TONE3, strict=False) or []
        a_py = lazy_pinyin(actual_clean, style=Style.TONE3, strict=False) or []
        
        mistakes = []
        
        # 逐字符比较
        min_len = min(len(t_py), len(a_py))
        correct_count = 0
        
        for i in range(min_len):
            if not t_py[i] or not a_py[i]:  # 跳过空拼音
                continue
                
            if t_py[i] == a_py[i]:
                correct_count += 1
            else:
                if i < len(target_clean):
                    mistakes.append({
                        "index": i,
                        "char": target_clean[i] if i < len(target_clean) else "",
                        "expected": t_py[i],
                        "actual": a_py[i] if i < len(a_py) else "(缺失)"
                    })
        
        # 处理长度不匹配的情况
        if len(t_py) != len(a_py):
            if len(t_py) > len(a_py):
                # 缺少字符
                for i in range(len(a_py), len(t_py)):
                    if i < len(target_clean):
                        mistakes.append({
                            "index": i,
                            "char": target_clean[i],
                            "expected": t_py[i],
                            "actual": "(缺失)"
                        })
            else:
                # 多余字符
                for i in range(len(t_py), len(a_py)):
                    mistakes.append({
                        "index": i,
                        "char": "(多余)",
                        "expected": "(无)",
                        "actual": a_py[i]
                    })
        
        # 计算匹配率
        total_chars = max(len(t_py), len(a_py)) or 1  # 避免除以零
        match_ratio = correct_count / total_chars
        
        # 使用序列匹配作为补充
        sequence_match = difflib.SequenceMatcher(None, t_py, a_py).ratio()
        final_match_ratio = (match_ratio + sequence_match) / 2
        
        logger.info(f"拼音比较完成: 匹配率={final_match_ratio:.2f}, 错误数={len(mistakes)}")
        return final_match_ratio, mistakes, t_py, a_py
    
    except Exception as e:
        logger.error(f"拼音比较失败: {e}")
        return 0.0, [], [], []

def evaluate_tones(target_py: List[str], actual_py: List[str]) -> float:
    """评估声调准确性"""
    if not target_py or not actual_py:
        return 0.0
    
    min_len = min(len(target_py), len(actual_py))
    if min_len == 0:
        return 0.0
    
    correct_tones = 0
    
    for i in range(min_len):
        # 提取声调数字 (拼音最后一个字符)
        target_tone = target_py[i][-1] if target_py[i] and target_py[i][-1].isdigit() else ""
        actual_tone = actual_py[i][-1] if actual_py[i] and actual_py[i][-1].isdigit() else ""
        
        if target_tone and actual_tone and target_tone == actual_tone:
            correct_tones += 1
    
    return correct_tones / min_len

def calculate_score(target_text: str, duration_sec: float, match_ratio: float, 
                   text_similarity: float, mistakes_count: int,
                   tone_accuracy: float = 1.0) -> Tuple[int, str]:
    """计算综合评分"""
    try:
        # 计算optimal_duration使用目标文本长度
        target_length = len(clean_text(target_text))
        optimal_duration = target_length * 0.8  # 每个字符约0.8秒
        
        # 时长评分 (0-20分)
        if 1.0 <= duration_sec <= optimal_duration * 2:
            duration_score = 20
        elif duration_sec < 1.0:
            duration_score = 5  # 太短
        elif duration_sec > optimal_duration * 3:
            duration_score = 10  # 太长
        else:
            duration_score = 15
        
        # 发音准确度评分 (0-40分)
        pronunciation_score = int(match_ratio * 40)
        
        # 声调准确度评分 (0-20分)
        tone_score = int(tone_accuracy * 20)
        
        # 文本识别准确度评分 (0-15分)
        text_score = int(text_similarity * 15)
        
        # 错误扣分 (0-5分扣分)
        error_penalty = min(mistakes_count * 2, 15)
        
        # 综合评分
        total_score = pronunciation_score + tone_score + text_score + duration_score - error_penalty
        total_score = max(0, min(100, total_score))  # 确保在0-100范围内
        
        # 生成评价
        if total_score >= 95:
            comment = "🌟 发音标准，语速完美，表现优秀！"
        elif total_score >= 85:
            comment = "✅ 发音准确，语速自然，继续保持！"
        elif total_score >= 75:
            comment = "👍 发音基本正确，有轻微问题需改进"
        elif total_score >= 60:
            comment = "📈 发音有明显错误，建议多加练习"
        else:
            comment = "💪 需要大量练习来改善发音和语速"
        
        logger.info(f"评分计算完成: 总分={total_score}, 发音={pronunciation_score}, " +
                   f"声调={tone_score}, 文本={text_score}, 时长={duration_score}, " +
                   f"扣分={error_penalty}")
        return total_score, comment
    
    except Exception as e:
        logger.error(f"评分计算失败: {e}")
        return 0, "评分计算出错"

def calculate_text_similarity(target: str, actual: str) -> float:
    """计算文本相似度"""
    try:
        target_clean = clean_text(target).replace(' ', '')
        actual_clean = clean_text(actual).replace(' ', '')
        
        if not target_clean and not actual_clean:
            return 1.0
        if not target_clean or not actual_clean:
            return 0.0
        
        similarity = difflib.SequenceMatcher(None, target_clean, actual_clean).ratio()
        return similarity
    except Exception as e:
        logger.error(f"文本相似度计算失败: {e}")
        return 0.0

def evaluate(audio_path: str, target_text: str) -> Dict[str, Any]:
    """主评估函数"""
    try:
        start_time = time.time()
        logger.info(f"开始评估音频: {audio_path}")
        
        # 转换为WAV格式
        wav_path = convert_to_wav(audio_path)
        
        # 分析音频质量
        audio_quality = analyze_audio_quality(wav_path)
        if audio_quality.get("silence_percentage", 0) > 80:
            logger.warning("音频静音部分过多")
            return EvaluationResult(
                target=target_text,
                transcript="(音频质量差)",
                score=0,
                comment="检测到音频质量不佳，请重新录制",
                mistakes=[],
                pinyin_target=[],
                pinyin_actual=[],
                analysis={
                    "duration": audio_quality.get("duration", 0),
                    "text_similarity": 0,
                    "pronunciation_accuracy": 0,
                    "tone_accuracy": 0,
                    "mistakes_count": 0,
                    "audio_quality": audio_quality
                },
                evaluation_time=round(time.time() - start_time, 2),
                error="音频质量不佳"
            ).__dict__
        
        # 语音识别
        user_text = transcribe(wav_path)
        if not user_text:
            logger.warning("语音识别结果为空")
            user_text = "(识别失败)"
        
        # 计算文本相似度
        text_similarity = calculate_text_similarity(target_text, user_text)
        
        # 拼音比较
        match_ratio, mistakes, t_py, a_py = compare_pinyin(target_text, user_text)
        
        # 评估声调准确性
        tone_accuracy = evaluate_tones(t_py, a_py)
        
        # 计算最终得分
        final_score, comment = calculate_score(
            target_text,
            audio_quality.get("duration", 0), 
            match_ratio, 
            text_similarity, 
            len(mistakes),
            tone_accuracy
        )
        
        # 格式化错误信息
        mistake_list = []
        for mistake in mistakes[:10]:  # 最多显示10个错误
            mistake_list.append({
                "char": mistake.get("char", ""),
                "expected": mistake.get("expected", ""),
                "actual": mistake.get("actual", "")
            })
        
        # 生成详细分析
        analysis = {
            "duration": audio_quality.get("duration", 0),
            "text_similarity": round(text_similarity, 3),
            "pronunciation_accuracy": round(match_ratio, 3),
            "tone_accuracy": round(tone_accuracy, 3),
            "mistakes_count": len(mistakes),
            "audio_quality": audio_quality
        }
        
        result = EvaluationResult(
            target=target_text,
            transcript=user_text,
            score=final_score,
            comment=comment,
            mistakes=mistake_list,
            pinyin_target=t_py,
            pinyin_actual=a_py,
            analysis=analysis,
            evaluation_time=round(time.time() - start_time, 2)
        )
        
        logger.info(f"评估完成: 用时{result.evaluation_time}s, 得分{final_score}")
        return result.__dict__
    
    except Exception as e:
        logger.error(f"评估过程失败: {e}", exc_info=True)
        return EvaluationResult(
            target=target_text,
            transcript="(评估失败)",
            score=0,
            comment="评估过程出现错误，请重试",
            mistakes=[],
            pinyin_target=[],
            pinyin_actual=[],
            analysis={
                "duration": 0,
                "text_similarity": 0,
                "pronunciation_accuracy": 0,
                "tone_accuracy": 0,
                "mistakes_count": 0,
                "audio_quality": {}
            },
            evaluation_time=0,
            error=str(e)
        ).__dict__