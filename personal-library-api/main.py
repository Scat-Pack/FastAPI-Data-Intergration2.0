from fastapi import FastAPI, Depends, HTTPException, UploadFile, File
import uuid
import boto3
from google.cloud.storage import Bucket
from sqlalchemy.orm import Session, declarative_base
from sqlalchemy import create_engine
from pydantic import BaseModel, Field
from database import Book, get_db

Base = declarative_base()
engine = create_engine('sqlite:///library.db')

app = FastAPI(title="Personal Library API", description="API for managing a personal library")
Base.metadata.create_all(engine)

class BookModel(BaseModel):
    title: str
    author: str
    year: int = Field(..., ge=1800, le=2025)

@app.post("/books/", response_model=BookModel)
def create_book(book: BookModel, db: Session = Depends(get_db)):
    db_book = Book(title=book.title, author=book.author, year=book.year)
    db.add(db_book)
    db.commit()
    db.refresh(db_book)
    return db_book

@app.get("/books/")
def get_books(db: Session = Depends(get_db)):
    return db.query(Book).all()

@app.get("/books/{book_id}")
def get_book(book_id: int, db: Session = Depends(get_db)):
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return book

@app.put("/books/{book_id}", response_model=BookModel)
def update_book(book_id: int, book: BookModel, db: Session = Depends(get_db)):
    db_book = db.query(Book).filter(Book.id == book_id).first()
    if not db_book:
        raise HTTPException(status_code=404, detail="Book not found")
    db_book.title = book.title
    db_book.author = book.author
    db_book.year = book.year
    db.commit()
    return db_book

@app.delete("/books/{book_id}")
def delete_book(book_id: int, db: Session = Depends(get_db)):
    db_book = db.query(Book).filter(Book.id == book_id).first()
    if not db_book:
        raise HTTPException(status_code=404, detail="Book not found")
    db.delete(db_book)
    db.commit()
    return {"message": "Book deleted"}

@app.get("/books/author/{author}")
def search_by_author(author: str, db: Session = Depends(get_db)):
    books = db.query(Book).filter(Book.author.ilike(f'%{author}%')).all()
    if not books:
        raise HTTPException(status_code=404, detail="No books found for that author")
    return books

@app.get("/books/year/{start_year}/{end_year}")
def year_range_filter(start_year: int, end_year: int, db: Session = Depends(get_db)):
    books = db.query(Book).filter(Book.year.between(start_year, end_year)).all()
    return books

@app.get("/books/")
def get_books(skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    return db.query(Book).offset(skip).limit(limit).all()

s3 = boto3.client("s3")
BUCKET = "your-bucket-name"
@app.post("/books/{book_id}/cover")
def upload_cover(book_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    book = db.query(Book).filter(Book.id == book_id).first()
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")

    ext = file.filename.rsplit(".", 1)[1]
    key = f'covers/{uuid.uuid4()}.{ext}'
    s3.upload_fileobj(file.file, BUCKET, key)

    book.cover_url = f"https://{BUCKET}.s3.amazonaws.com/{key}"
    db.commit()
    return {"cover URL:": book.cover_url}
