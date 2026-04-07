import os
from dotenv import load_dotenv

ENV=os.getenv("ENV", "dev")
if ENV == 'local':
    load_dotenv()

class Settings:
    MODEL=os.getenv("MODEL","")
    AWS_BEARER_TOKEN_BEDROCK=os.getenv("AWS_BEARER_TOKEN_BEDROCK", "")

settings = Settings()


if __name__ == '__main__':
    print("api_key: " + settings.MODEL)
    print("endpoint: " + settings.AWS_BEARER_TOKEN_BEDROCK)
