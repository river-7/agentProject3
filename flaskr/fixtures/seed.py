from flaskr import create_app
from flaskr.db import get_db
from werkzeug.security import generate_password_hash

with create_app().app_context():
    db = get_db()
    for n, name in enumerate(('river','lin'),1):
        db.execute('INSERT INTO user VALUES (?,?,?)',(n,name,generate_password_hash(name+'-pilot')))
        db.execute('INSERT INTO post VALUES (?,?,?,?,?)',
                   (n,n,f'2025-01-0{n} 10:00:00','Journal '+name,'Archive '+name))
    db.commit()
