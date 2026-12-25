// Local Docker Desktop preview. Keep the browser origin used by VisaPilot.
export default {
  preview: {
    host: "0.0.0.0",
    port: 5173,
    strictPort: true,
    cors: false,
    proxy: {
      "/api/v1/passport/scan": {
        target: "http://host.docker.internal:8000",
        changeOrigin: false,
        timeout: 480000,
        proxyTimeout: 480000
      },
      "/api/": {
        target: "http://host.docker.internal:8000",
        changeOrigin: false,
        timeout: 180000,
        proxyTimeout: 180000
      }
    }
  }
}

