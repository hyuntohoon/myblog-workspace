// CloudFront viewer-request function for the default (S3) behaviour.
function handler(event) {
  var request = event.request;
  var uri = request.uri;

  // The bare domain only redirects: sign-in and saved state belong to the www origin.
  var host = request.headers.host && request.headers.host.value;
  if (host === 'ratemymusic.blog') {
    var query = [];
    for (var key in request.querystring) {
      var entry = request.querystring[key];
      var values = entry.multiValue || [entry];
      for (var i = 0; i < values.length; i++) {
        query.push(values[i].value === '' ? key : key + '=' + values[i].value);
      }
    }
    return {
      statusCode: 301,
      statusDescription: 'Moved Permanently',
      headers: {
        location: { value: 'https://www.ratemymusic.blog' + uri + (query.length ? '?' + query.join('&') : '') }
      }
    };
  }

  // 이미 파일 확장자가 있거나, /로 끝나면 그대로 통과
  if (uri.includes('.') || uri.endsWith('/')) {
    return request;
  }

  // Astro directory format: /write → /write/index.html
  request.uri = uri + '/index.html';
  return request;
}
