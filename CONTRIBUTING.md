# Contributing to Hand Tracking Control

Terima kasih atas minat Anda untuk berkontribusi pada Hand Tracking Control! 🚀

## 🛠️ Development Setup

### Prerequisites
- Python 3.10 atau lebih baru
- Git untuk version control
- Kamera/webcam untuk testing

### Getting Started

1. **Fork repository ini**
2. **Clone fork Anda:**
   ```bash
   git clone https://github.com/YOUR_USERNAME/Hand_Tracking_Control.git
   cd Hand_Tracking_Control
   ```

3. **Setup virtual environment:**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # macOS/Linux
   # atau .venv\Scripts\activate  # Windows
   ```

4. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

5. **Run tests untuk memastikan semuanya bekerja:**
   ```bash
   pytest tests/unit/ tests/property/
   ```

## 📋 Contribution Guidelines

### Code Style
- Ikuti PEP 8 Python style guide
- Gunakan type hints untuk semua function signatures
- Tambahkan docstrings untuk public methods dan classes
- Maksimal 88 karakter per line (Black formatter standard)

### Testing
- **Unit tests**: Wajib untuk semua fitur baru
- **Property tests**: Gunakan Hypothesis untuk logic yang complex
- **Integration tests**: Untuk fitur yang melibatkan hardware (kamera)
- Target coverage: minimum 80%

### Commit Messages
Format: `<type>(<scope>): <description>`

**Types:**
- `feat`: Fitur baru
- `fix`: Bug fix
- `docs`: Documentation changes
- `test`: Menambah atau memperbaiki tests
- `refactor`: Code refactoring
- `perf`: Performance improvements

**Examples:**
- `feat(gesture): add custom gesture mapping support`
- `fix(camera): handle timeout error gracefully`
- `docs(readme): update installation instructions`

### Pull Request Process

1. **Buat branch untuk fitur/fix Anda:**
   ```bash
   git checkout -b feat/gesture-customization
   # atau
   git checkout -b fix/camera-timeout-issue
   ```

2. **Develop dan test changes Anda**

3. **Run full test suite:**
   ```bash
   pytest tests/unit/ tests/property/
   ```

4. **Update documentation jika diperlukan**

5. **Commit changes dengan clear message:**
   ```bash
   git commit -m "feat(gesture): add thumbs down gesture recognition"
   ```

6. **Push ke fork Anda:**
   ```bash
   git push origin feat/gesture-customization
   ```

7. **Buat Pull Request dengan:**
   - Clear title dan description
   - Screenshots/videos jika applicable
   - Link ke related issues
   - Test results

## 🐛 Bug Reports

Gunakan [GitHub Issues](https://github.com/imron10/Hand_Tracking_Control/issues) untuk bug reports.

**Template:**
```markdown
**Describe the bug**
A clear and concise description of what the bug is.

**To Reproduce**
Steps to reproduce the behavior:
1. Go to '...'
2. Click on '....'
3. See error

**Expected behavior**
What you expected to happen.

**Screenshots/Videos**
If applicable, add screenshots or screen recordings.

**Environment:**
 - OS: [e.g. macOS 12.6]
 - Python Version: [e.g. 3.10.8] 
 - Camera: [e.g. Built-in FaceTime HD Camera]

**Additional context**
Add any other context about the problem here.
```

## 💡 Feature Requests

Gunakan [GitHub Issues](https://github.com/imron10/Hand_Tracking_Control/issues) dengan label "enhancement".

**Template:**
```markdown
**Is your feature request related to a problem?**
A clear description of what the problem is.

**Describe the solution you'd like**
A clear description of what you want to happen.

**Describe alternatives you've considered**
Alternative solutions or features you've considered.

**Additional context**
Screenshots, mockups, atau context lainnya.
```

## 🎯 Development Areas

Kami menerima kontribusi di area-area ini:

### 🔥 High Priority
- New gesture recognition (peace sign, ok sign, etc.)
- Multi-hand gesture combinations
- Performance optimizations
- Cross-platform compatibility improvements

### 🚀 Enhancement Ideas  
- Voice command integration
- Gesture customization UI
- Real-time gesture training
- Multiple camera support
- Accessibility features

### 📚 Documentation
- Video tutorials
- API documentation improvements
- Internationalization (i18n)
- Best practices guide

## 🧪 Testing Guidelines

### Unit Tests
```python
# tests/unit/test_new_feature.py
import pytest
from src.new_feature import NewFeature

class TestNewFeature:
    def test_basic_functionality(self):
        feature = NewFeature()
        result = feature.process(input_data)
        assert result == expected_output
```

### Property Tests
```python
# tests/property/test_new_feature.py
from hypothesis import given, strategies as st
from src.new_feature import NewFeature

# Feature: hand-tracking-app, Property X: Description
@given(input_data=st.integers(min_value=0, max_value=100))
def test_property_invariant(input_data):
    feature = NewFeature()
    result = feature.process(input_data)
    assert 0 <= result <= 100  # Invariant property
```

## 📞 Questions?

- **GitHub Discussions**: Untuk pertanyaan umum dan diskusi
- **Issues**: Untuk bug reports dan feature requests
- **Email**: [Anda bisa mencantumkan email jika ingin]

## 📜 License

Dengan berkontribusi, Anda setuju bahwa kontribusi Anda akan dilisensikan di bawah MIT License yang sama dengan proyek ini.

---

**Terima kasih telah berkontribusi! 🙏**