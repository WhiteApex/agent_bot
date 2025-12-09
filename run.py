import os, sys, asyncio
sys.path.insert(0, os.path.dirname(__file__))  # добавляем корень проекта в PYTHONPATH

from app.main import main

if __name__ == "__main__":
    asyncio.run(main())