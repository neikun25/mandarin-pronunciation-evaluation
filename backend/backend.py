from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
import logging
from datetime import datetime
import uuid
from evaluate import evaluate
from werkzeug.utils import secure_filename
import json
from concurrent.futures import ThreadPoolExecutor
import threading
from typing import Dict
from gtts import gTTS
import base64
import time
from pathlib import Path

app = Flask(__name__, static_folder='static')
CORS(app, resources={
    r"/api/*": {
        "origins": ["http://localhost:5173"],
        "methods": ["GET", "POST", "OPTIONS"],
        "allow_headers": ["Content-Type"]
    },
    r"/generate_audio": {
        "origins": ["http://localhost:5173"],
        "methods": ["POST", "OPTIONS"],
        "allow_headers": ["Content-Type"]
    }
})

# 配置
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
UPLOAD_FOLDER = "uploads"
LOG_FOLDER = "logs"
ALLOWED_EXTENSIONS = {'wav', 'mp3', 'webm', 'ogg', 'm4a', 'flac'}
AUDIO_CACHE_FOLDER = "audio_cache"
STATIC_AUDIO_FOLDER = "static/audio"

# 创建必要的文件夹
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(LOG_FOLDER, exist_ok=True)
os.makedirs('static', exist_ok=True)
os.makedirs(AUDIO_CACHE_FOLDER, exist_ok=True)

# 线程池执行器 (增加线程数)
executor = ThreadPoolExecutor(max_workers=8)
evaluation_lock = threading.Lock()

# 设置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(f'{LOG_FOLDER}/app.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def allowed_file(filename):
    """检查文件扩展名是否被允许"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def save_evaluation_log(data):
    """保存评估日志"""
    try:
        log_file = f"{LOG_FOLDER}/evaluations.json"
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "target": data.get("target"),
            "transcript": data.get("transcript"),
            "score": data.get("score"),
            "mistakes_count": len(data.get("mistakes", []))
        }
        
        # 读取现有日志
        logs = []
        if os.path.exists(log_file):
            try:
                with open(log_file, 'r', encoding='utf-8') as f:
                    logs = json.load(f)
            except:
                logs = []
        
        logs.append(log_entry)
        
        # 保持最近1000条记录
        if len(logs) > 1000:
            logs = logs[-1000:]
        
        # 保存日志
        with open(log_file, 'w', encoding='utf-8') as f:
            json.dump(logs, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error(f"保存日志失败: {e}")

def generate_audio(text: str) -> str:
    """生成目标文本的语音并返回base64编码的音频数据"""
    try:
        # 检查缓存
        cache_key = f"{hash(text)}.mp3"
        cache_path = os.path.join(AUDIO_CACHE_FOLDER, cache_key)
        
        # 确保缓存目录存在
        os.makedirs(AUDIO_CACHE_FOLDER, exist_ok=True)
        
        if os.path.exists(cache_path):
            with open(cache_path, 'rb') as f:
                audio_data = f.read()
            return base64.b64encode(audio_data).decode('utf-8')
        
        # 使用gTTS生成语音(使用新的语言代码)
        tts = gTTS(text=text, lang='zh-CN')  # 使用zh-CN而不是zh-cn
        
        # 保存到缓存文件
        tts.save(cache_path)
        
        # 读取文件内容并转换为base64
        with open(cache_path, 'rb') as f:
            audio_data = f.read()
        
        return base64.b64encode(audio_data).decode('utf-8')
    except Exception as e:
        logger.error(f"生成语音失败: {e}")
        return ""
    
def run_evaluation(filepath: str, target_text: str, file_id: str, original_extension: str) -> Dict:
    """执行评估的辅助函数"""
    with evaluation_lock:
        try:
            logger.info(f"开始评估: 目标文本='{target_text}'")
            start_time = time.time()
            result = evaluate(filepath, target_text)
            
            # 添加额外信息
            result["file_id"] = file_id
            result["timestamp"] = datetime.now().isoformat()
            result["audio_format"] = original_extension
            
            # 生成目标文本的标准发音
            result["standard_audio"] = generate_audio(target_text)
            
            # 保存评估日志
            save_evaluation_log(result)
            
            logger.info(f"评估完成: 得分={result.get('score')}, 耗时={time.time()-start_time:.2f}s")
            
            # 清理临时文件
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
                wav_path = filepath.rsplit(".", 1)[0] + ".wav"
                if os.path.exists(wav_path):
                    os.remove(wav_path)
            except Exception as e:
                logger.warning(f"清理临时文件失败: {e}")
            
            return result
        except Exception as e:
            logger.error(f"评估过程中出错: {e}")
            return {
                "error": "评估过程中出错",
                "file_id": file_id,
                "timestamp": datetime.now().isoformat()
            }

@app.route("/api/", methods=["GET"])
def index():
    """健康检查端点"""
    return send_from_directory('static', 'pf.html')

@app.route("/api/evaluate", methods=["POST"])
def evaluate_audio():
    """音频评估端点"""
    try:
        # 检查文件是否存在
        if "audio" not in request.files:
            logger.warning("没有上传音频文件")
            return jsonify({"error": "没有上传音频文件"}), 400

        audio = request.files["audio"]
        target_text = request.form.get("target", "我爱学习普通话").strip()
        
        # 验证文件
        if audio.filename == '':
            logger.warning("未选择文件")
            return jsonify({"error": "未选择文件"}), 400
        
        if not allowed_file(audio.filename):
            logger.warning(f"不支持的文件格式: {audio.filename}")
            return jsonify({"error": "不支持的音频格式"}), 400
        
        if not target_text:
            logger.warning("目标文本为空")
            return jsonify({"error": "目标文本不能为空"}), 400
        
        # 生成唯一文件名
        file_id = str(uuid.uuid4())
        original_extension = audio.filename.rsplit('.', 1)[1].lower()
        filename = f"{file_id}.{original_extension}"
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        
        # 保存文件
        audio.save(filepath)
        logger.info(f"音频文件已保存: {filepath}")
        
        # 使用线程池执行评估，避免阻塞
        future = executor.submit(run_evaluation, filepath, target_text, file_id, original_extension)
        result = future.result()
        
        return jsonify(result)
    
    except Exception as e:
        logger.error(f"评估失败: {str(e)}", exc_info=True)
        return jsonify({"error": "服务器内部错误，请稍后重试"}), 500

@app.route("/api/generate_audio", methods=["POST"])
def generate_standard_audio():
    """生成标准发音的音频"""
    try:
        data = request.get_json()
        text = data.get("text", "").strip()

        if not text:
            return jsonify({"error": "文本不能为空"}), 400
        
        audio_data = generate_audio(text)
        
        return jsonify({
            "audio_data": audio_data,
            "text": text
        })
    except Exception as e:
        logger.error(f"生成标准发音失败: {e}")
        return jsonify({"error": "生成标准发音失败"}), 500

@app.route("/api/stats", methods=["GET"])
def get_stats():
    """获取统计信息"""
    try:
        log_file = f"{LOG_FOLDER}/evaluations.json"
        if not os.path.exists(log_file):
            return jsonify({"total_evaluations": 0, "average_score": 0})
        
        with open(log_file, 'r', encoding='utf-8') as f:
            logs = json.load(f)
        
        if not logs:
            return jsonify({"total_evaluations": 0, "average_score": 0})
        
        total = len(logs)
        scores = [log.get("score", 0) for log in logs if log.get("score")]
        avg_score = sum(scores) / len(scores) if scores else 0
        
        # 最近7天的统计
        recent_logs = logs[-50:]  # 最近50条记录
        recent_avg = sum(log.get("score", 0) for log in recent_logs) / len(recent_logs) if recent_logs else 0
        
        return jsonify({
            "total_evaluations": total,
            "average_score": round(avg_score, 1),
            "recent_average_score": round(recent_avg, 1),
            "recent_count": len(recent_logs)
        })
    
    except Exception as e:
        logger.error(f"获取统计信息失败: {e}")
        return jsonify({"error": "获取统计信息失败"}), 500

@app.route("/api/health", methods=["GET"])
def health_check():
    """健康检查端点"""
    try:
        # 检查模型是否加载
        from evaluate import model
        if model is None:
            return jsonify({"status": "error", "message": "模型未加载"}), 500
        
        # 检查上传文件夹是否可写
        test_file = os.path.join(UPLOAD_FOLDER, "test.txt")
        try:
            with open(test_file, "w") as f:
                f.write("test")
            os.remove(test_file)
        except Exception as e:
            return jsonify({"status": "error", "message": "上传文件夹不可写"}), 500
        
        return jsonify({
            "status": "healthy",
            "model": "loaded",
            "timestamp": datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500
        

@app.errorhandler(413)
def too_large(e):
    return jsonify({"error": "文件太大，请上传小于16MB的音频文件"}), 413

@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "接口不存在"}), 404

@app.errorhandler(500)
def internal_error(e):
    logger.error(f"服务器内部错误: {e}")
    return jsonify({"error": "服务器内部错误"}), 500

if __name__ == "__main__":
    logger.info("启动普通话发音评分系统...")
    # 延迟加载模型
    import threading
    def load_model():
        from evaluate import model
        logger.info("Whisper模型加载状态: %s", "已加载" if model else "未加载")
    
    threading.Thread(target=load_model).start()
    app.run(host="0.0.0.0", port=5000, debug=True)