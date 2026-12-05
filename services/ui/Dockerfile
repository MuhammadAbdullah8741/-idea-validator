FROM nginx:1.29.3-alpine
COPY . /usr/share/nginx/html
COPY config.template.js /etc/nginx/templates/config.js.template
COPY default.conf /etc/nginx/conf.d/default.conf
ENV NGINX_ENVSUBST_OUTPUT_DIR=/usr/share/nginx/html
EXPOSE 80
