import sqlalchemy as sa

metadata = sa.MetaData()


def timestamp(name: str = "created_at") -> sa.Column:
    return sa.Column(
        name,
        sa.DateTime(timezone=True),
        nullable=False,
        server_default=sa.func.now(),
    )


users = sa.Table(
    "users",
    metadata,
    sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
    sa.Column("username", sa.String(32), nullable=False),
    sa.UniqueConstraint("username"),
    sa.Column("first_name", sa.String(64), nullable=False),
    sa.Column("last_name", sa.String(64), nullable=False),
    sa.Column("password_hash", sa.Text, nullable=False),
    sa.Column("birth_date", sa.Date, nullable=False),
    sa.Column(
        "following_version", sa.BigInteger, nullable=False, server_default="0"
    ),
    timestamp(),
    sa.CheckConstraint(
        "username ~ '^[a-z0-9_]{3,32}$' "
        "AND trim(first_name) <> '' AND trim(last_name) <> ''"
    ),
)

user_sessions = sa.Table(
    "sessions",
    metadata,
    sa.Column("id", sa.Uuid, primary_key=True),
    sa.Column(
        "user_id",
        sa.BigInteger,
        sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("refresh_hash", sa.LargeBinary, nullable=False),
    sa.UniqueConstraint("refresh_hash"),
    timestamp(),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("revoked_at", sa.DateTime(timezone=True)),
    sa.CheckConstraint("expires_at > created_at"),
)

categories = sa.Table(
    "categories",
    metadata,
    sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
    sa.Column("name", sa.String(64), nullable=False),
    sa.UniqueConstraint("name"),
)

posts = sa.Table(
    "posts",
    metadata,
    sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
    sa.Column(
        "author_id",
        sa.BigInteger,
        sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column(
        "category_id",
        sa.BigInteger,
        sa.ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("title", sa.String(120), nullable=False),
    sa.Column("content", sa.String(1000), nullable=False),
    timestamp(),
    timestamp("updated_at"),
    sa.Column("age_rating", sa.SmallInteger),
    sa.Column("sentiment", sa.String(8)),
    sa.CheckConstraint("trim(title) <> '' AND trim(content) <> ''"),
    sa.CheckConstraint("(age_rating IS NULL) = (sentiment IS NULL)"),
    sa.CheckConstraint(
        "age_rating IN (0,6,12,16,18) "
        "AND sentiment IN ('positive','neutral','negative')"
    ),
)

analysis_jobs = sa.Table(
    "analysis_jobs",
    metadata,
    sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
    sa.Column(
        "post_id",
        sa.BigInteger,
        sa.ForeignKey("posts.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    ),
    sa.Column("attempts", sa.SmallInteger, nullable=False, server_default="0"),
    sa.Column(
        "available_at",
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
    ),
    sa.CheckConstraint("attempts BETWEEN 0 AND 3"),
)


comments = sa.Table(
    "comments",
    metadata,
    sa.Column("id", sa.BigInteger, sa.Identity(), primary_key=True),
    sa.Column(
        "post_id",
        sa.BigInteger,
        sa.ForeignKey("posts.id", ondelete="CASCADE"),
        nullable=False,
    ),
    sa.Column(
        "author_id",
        sa.BigInteger,
        sa.ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    ),
    sa.Column("content", sa.String(500), nullable=False),
    timestamp(),
    timestamp("updated_at"),
    sa.CheckConstraint("trim(content)<>''"),
)

likes = sa.Table(
    "post_likes",
    metadata,
    sa.Column(
        "post_id",
        sa.BigInteger,
        sa.ForeignKey("posts.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column(
        "user_id",
        sa.BigInteger,
        sa.ForeignKey("users.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
    timestamp(),
)

follows = sa.Table(
    "follows",
    metadata,
    sa.Column(
        "follower_id",
        sa.BigInteger,
        sa.ForeignKey("users.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
    sa.Column(
        "followee_id",
        sa.BigInteger,
        sa.ForeignKey("users.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
    timestamp(),
    sa.CheckConstraint("follower_id<>followee_id"),
)

outbox = sa.Table(
    "feed_outbox",
    metadata,
    sa.Column(
        "post_id",
        sa.BigInteger,
        sa.ForeignKey("posts.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    sa.Column(
        "last_follower_id", sa.BigInteger, nullable=False, server_default="0"
    ),
    timestamp("available_at"),
    sa.Column("attempts", sa.Integer, nullable=False, server_default="0"),
)


sa.Index("posts_all", posts.c.created_at.desc(), posts.c.id.desc())
sa.Index(
    "posts_author",
    posts.c.author_id,
    posts.c.created_at.desc(),
    posts.c.id.desc(),
)
sa.Index(
    "posts_category",
    posts.c.category_id,
    posts.c.created_at.desc(),
    posts.c.id.desc(),
)
sa.Index(
    "analysis_jobs_available",
    analysis_jobs.c.available_at,
    analysis_jobs.c.id,
    postgresql_where=analysis_jobs.c.available_at.is_not(None),
)
sa.Index(
    "comment_page", comments.c.post_id, comments.c.created_at, comments.c.id
)
sa.Index("reverse_follows", follows.c.followee_id, follows.c.follower_id)
sa.Index(
    "active_sessions",
    user_sessions.c.user_id,
    postgresql_where=user_sessions.c.revoked_at.is_(None),
)
sa.Index("feed_jobs", outbox.c.available_at, outbox.c.post_id)
