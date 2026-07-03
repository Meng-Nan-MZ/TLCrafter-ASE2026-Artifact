FROM python:3.10-slim

WORKDIR /artifact

COPY TLCrafter/requirements.txt /artifact/TLCrafter/requirements.txt
RUN pip install --no-cache-dir -r /artifact/TLCrafter/requirements.txt

COPY . /artifact

WORKDIR /artifact/TLCrafter/src
EXPOSE 7900

CMD ["python", "frontend.py"]

