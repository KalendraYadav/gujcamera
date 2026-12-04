import { validateOutboundCameraUrl } from './ssrf-guard.util';

describe('validateOutboundCameraUrl (SSRF & Rebinding Guard)', () => {
  it('blocks AWS/GCP/Azure cloud metadata IPs and hostnames in all environments', async () => {
    await expect(
      validateOutboundCameraUrl('http://169.254.169.254/latest/meta-data', {
        isProduction: false,
      }),
    ).rejects.toThrow();

    await expect(
      validateOutboundCameraUrl('http://metadata.google.internal/computeMetadata/v1/', {
        isProduction: false,
      }),
    ).rejects.toThrow();
  });

  it('blocks loopback and non-allowlisted private IPs in production mode', async () => {
    await expect(
      validateOutboundCameraUrl('rtsp://127.0.0.1:6379/', {
        isProduction: true,
        allowPrivateCidrsEnv: '10.20.0.0/16',
      }),
    ).rejects.toThrow();

    await expect(
      validateOutboundCameraUrl('rtsp://192.168.1.50:554/live', {
        isProduction: true,
        allowPrivateCidrsEnv: '10.20.0.0/16',
      }),
    ).rejects.toThrow();
  });

  it('permits administrator-allowlisted private CCTV subnets in production mode', async () => {
    const result = await validateOutboundCameraUrl('rtsp://10.20.4.15:554/Streaming/Channels/101', {
      isProduction: true,
      allowPrivateCidrsEnv: '10.20.0.0/16',
    });

    expect(result.hostname).toBe('10.20.4.15');
    expect(result.port).toBe(554);
    expect(result.resolvedAddresses).toEqual(['10.20.4.15']);
  });

  it('blocks unsupported URL schemes such as file:// or gopher://', async () => {
    await expect(
      validateOutboundCameraUrl('file:///etc/passwd', { isProduction: true }),
    ).rejects.toThrow();
  });
});
