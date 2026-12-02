"use client";

import { useState } from "react";
import type { components } from "@/lib/api/generated";
import { describeApiError } from "@/lib/api/errors";
import { storeApi } from "@/lib/api/store";
import { useAccountHint } from "../account/useAccountHint";
import { Field } from "../forms/fields";
import { Stars } from "./Stars";
import { StarInput } from "./StarInput";

type Review = components["schemas"]["Review"];

const dateFormat = new Intl.DateTimeFormat("ar-EG-u-nu-latn", { year: "numeric", month: "long", day: "numeric" });

function ReviewItem({ review }: { review: Review }) {
  return (
    <li className="review">
      <div className="review-head">
        <Stars value={review.rating} size={14} label={`${review.rating} من 5`} />
        <b>{review.name}</b>
        {review.is_verified_buyer ? <span className="flag flag--ok">اشترى المنتج</span> : null}
        <time dateTime={review.created_at}>{dateFormat.format(new Date(review.created_at))}</time>
      </div>
      {review.title ? <h4>{review.title}</h4> : null}
      <p>{review.body}</p>
      {review.admin_reply ? (
        <p className="review-reply">
          <b>رد شيتاكي:</b> {review.admin_reply}
        </p>
      ) : null}
    </li>
  );
}

/** Approved reviews: the first page comes from the server, "load more" fetches the rest. */
export function ReviewsList({ slug, initial, total }: { slug: string; initial: Review[]; total: number }) {
  const [reviews, setReviews] = useState(initial);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);

  if (!reviews.length) return <p className="note">لسه مفيش تقييمات. كن أول واحد يقيّم المنتج.</p>;

  const loadMore = async () => {
    setLoading(true);
    setFailed(false);
    try {
      const next = await storeApi.listReviews(slug, { page: page + 1 });
      setReviews((current) => [...current, ...next.results.filter((r) => !current.some((c) => c.id === r.id))]);
      setPage(page + 1);
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  };

  return (
    <>
      <ul className="review-list">
        {reviews.map((review) => (
          <ReviewItem key={review.id} review={review} />
        ))}
      </ul>
      {reviews.length < total ? (
        <button type="button" className="btn btn--outline" onClick={loadMore} disabled={loading}>
          {loading ? "بنحمّل…" : "تقييمات أكتر"}
        </button>
      ) : null}
      {failed ? <p className="form-err">مقدرناش نحمّل التقييمات، جرّب تاني.</p> : null}
    </>
  );
}

const MAX_BODY = 1000;

/** "اكتب تقييمك": moderated, so success says it appears after review. */
export function ReviewForm({ slug }: { slug: string }) {
  const signedIn = useAccountHint();
  const [rating, setRating] = useState(0);
  const [name, setName] = useState("");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [website, setWebsite] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [formError, setFormError] = useState("");
  const [done, setDone] = useState("");
  const [sending, setSending] = useState(false);

  if (done) {
    return (
      <div className="panel notice" role="status">
        <p>
          <b>شكراً لتقييمك!</b> {done}
        </p>
      </div>
    );
  }

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const found: Record<string, string> = {};
    if (!rating) found.rating = "اختار عدد النجوم";
    if (!signedIn && name.trim().length < 2) found.name = "اكتب اسمك";
    if (body.trim().length < 10) found.body = "اكتب 10 حروف على الأقل";
    setErrors(found);
    setFormError("");
    if (Object.keys(found).length) return;
    setSending(true);
    try {
      const result = await storeApi.createReview(slug, {
        rating,
        ...(signedIn ? {} : { name: name.trim() }),
        title: title.trim(),
        body: body.trim(),
        website,
      });
      setDone(result.message || "تقييمك هيظهر بعد المراجعة");
    } catch (error) {
      setFormError(
        describeApiError(error).status === 429
          ? "بعتّ تقييمات كتير، جرّب بعد شوية."
          : "مقدرناش نبعت التقييم، جرّب تاني.",
      );
    } finally {
      setSending(false);
    }
  };

  return (
    <form className="panel review-form" onSubmit={submit} noValidate>
      <h3>اكتب تقييمك</h3>
      <div className={`field${errors.rating ? " has-error" : ""}`}>
        <span className="field-label" id="rating-label">
          تقييمك
        </span>
        <StarInput value={rating} onChange={setRating} invalid={!!errors.rating} describedBy={errors.rating ? "rating-err" : undefined} />
        {errors.rating ? (
          <small id="rating-err" className="field-err">
            {errors.rating}
          </small>
        ) : null}
      </div>
      {signedIn ? null : (
        <Field label="اسمك" error={errors.name}>
          {(props) => <input {...props} maxLength={60} autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} />}
        </Field>
      )}
      <Field label="عنوان التقييم (اختياري)">
        {(props) => <input {...props} maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} />}
      </Field>
      <Field label="رأيك في المنتج" error={errors.body} hint={`${body.length} / ${MAX_BODY}`}>
        {(props) => <textarea {...props} rows={4} maxLength={MAX_BODY} value={body} onChange={(e) => setBody(e.target.value)} />}
      </Field>
      <div className="hp" aria-hidden="true">
        <label>
          Website
          <input tabIndex={-1} autoComplete="off" value={website} onChange={(e) => setWebsite(e.target.value)} />
        </label>
      </div>
      {formError ? (
        <p className="form-err" role="alert">
          {formError}
        </p>
      ) : null}
      <button type="submit" className="btn btn--green" disabled={sending}>
        {sending ? "بنبعت…" : "ابعت التقييم"}
      </button>
    </form>
  );
}
