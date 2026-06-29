import { useState } from 'react';
import { Wifi, Key, Send, Loader2, CheckCircle2, AlertCircle } from 'lucide-react';

export default function WifiConfigPanel() {
  const [ssid, setSsid] = useState('');
  const [password, setPassword] = useState('');
  const [status, setStatus] = useState('idle'); // idle, connecting, success, error
  const [message, setMessage] = useState('');

  const handleConnect = async (e) => {
    e.preventDefault();
    if (!ssid) return;

    setStatus('connecting');
    setMessage('Đang gửi yêu cầu kết nối mạng Wi-Fi tới Robot...');

    try {
      const hostParam = new URLSearchParams(window.location.search).get('host');
      const targetHost = hostParam ? `http://${hostParam}` : '';
      
      const response = await fetch(`${targetHost}/api/wifi/connect`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ ssid, password }),
      });

      if (response.ok) {
        const data = await response.json();
        setMessage(data.message || 'Yêu cầu kết nối đang thực thi. Nếu nhập sai mật khẩu, điểm phát Wi-Fi của Robot sẽ tự phục hồi sau 15 giây.');
      } else {
        setStatus('error');
        setMessage('Gửi yêu cầu thất bại. Vui lòng kiểm tra lại kết nối mạng dây.');
      }
    } catch (err) {
      console.error(err);
      setStatus('error');
      setMessage('Không thể kết nối đến Web Server của Robot. Vui lòng kiểm tra lại.');
    }
  };

  return (
    <div className="bento-card col-4" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
      <div className="card-header">
        <div className="card-title">
          <Wifi size={18} strokeWidth={2} aria-hidden="true" style={{ color: '#10b981' }} /> Cấu hình Wi-Fi Robot
        </div>
        <div className="card-subtitle">WIRELESS ACCESS</div>
      </div>

      {status === 'idle' && (
        <form onSubmit={handleConnect} style={{ display: 'flex', flexDirection: 'column', gap: '12px', marginTop: '4px' }}>
          {/* SSID Input */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            <label style={{ fontSize: '11px', color: 'var(--color-text-secondary)' }}>Tên Wi-Fi (SSID)</label>
            <div style={{ position: 'relative' }}>
              <Wifi size={14} style={{ position: 'absolute', left: '10px', top: '11px', color: 'rgba(255,255,255,0.4)' }} />
              <input
                type="text"
                placeholder="Ví dụ: Phuc Bang"
                value={ssid}
                onChange={(e) => setSsid(e.target.value)}
                required
                style={{
                  width: '100%',
                  padding: '8px 12px 8px 32px',
                  background: 'rgba(255,255,255,0.03)',
                  border: '1px solid rgba(255,255,255,0.1)',
                  borderRadius: '6px',
                  color: 'white',
                  fontSize: '13px'
                }}
              />
            </div>
          </div>

          {/* Password Input */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            <label style={{ fontSize: '11px', color: 'var(--color-text-secondary)' }}>Mật khẩu Wi-Fi</label>
            <div style={{ position: 'relative' }}>
              <Key size={14} style={{ position: 'absolute', left: '10px', top: '11px', color: 'rgba(255,255,255,0.4)' }} />
              <input
                type="password"
                placeholder="Nhập mật khẩu..."
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                style={{
                  width: '100%',
                  padding: '8px 12px 8px 32px',
                  background: 'rgba(255,255,255,0.03)',
                  border: '1px solid rgba(255,255,255,0.1)',
                  borderRadius: '6px',
                  color: 'white',
                  fontSize: '13px'
                }}
              />
            </div>
          </div>

          <button
            type="submit"
            className="action-button primary"
            style={{
              marginTop: '6px',
              padding: '10px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '8px',
              fontSize: '13px',
              fontWeight: 'bold'
            }}
          >
            <Send size={14} /> Kết nối mạng Wi-Fi
          </button>
        </form>
      )}

      {status !== 'idle' && (
        <div style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          textAlign: 'center',
          gap: '12px',
          padding: '16px 12px',
          background: 'rgba(255,255,255,0.01)',
          borderRadius: '8px',
          border: '1px dashed rgba(255,255,255,0.05)',
          marginTop: '4px'
        }}>
          {status === 'connecting' && (
            <>
              <Loader2 className="animate-spin" size={28} style={{ color: '#f59e0b' }} />
              <div style={{ fontSize: '13px', color: 'white', fontWeight: 'bold' }}>Robot Đang Kết Nối Mạng</div>
              <div style={{ fontSize: '11px', color: 'var(--color-text-secondary)', lineHeight: '1.4' }}>
                {message}
              </div>
              <button
                onClick={() => setStatus('idle')}
                className="action-button secondary"
                style={{ fontSize: '11px', padding: '4px 10px', marginTop: '6px' }}
              >
                Quay lại cấu hình
              </button>
            </>
          )}

          {status === 'error' && (
            <>
              <AlertCircle size={28} style={{ color: '#ef4444' }} />
              <div style={{ fontSize: '13px', color: '#ef4444', fontWeight: 'bold' }}>Gặp Lỗi Kết Nối</div>
              <div style={{ fontSize: '11px', color: 'var(--color-text-secondary)', lineHeight: '1.4' }}>
                {message}
              </div>
              <button
                onClick={() => setStatus('idle')}
                className="action-button primary"
                style={{ fontSize: '12px', padding: '6px 12px', marginTop: '6px' }}
              >
                Thử lại
              </button>
            </>
          )}
        </div>
      )}
    </div>
  );
}
