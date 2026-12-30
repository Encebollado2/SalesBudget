package com.salesbudget.mobile.main

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.LinearGradient
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Shader
import android.os.Build
import android.util.AttributeSet
import android.view.View
import android.view.animation.LinearInterpolator
import androidx.core.content.ContextCompat
import com.salesbudget.mobile.R
import kotlin.math.roundToInt

/**
 * Decorative placeholders for the dashboard, not sales data.
 * The animation only runs while this view is visible and attached.
 */
class SkeletonDashboardView @JvmOverloads constructor(
    context: Context,
    attrs: AttributeSet? = null,
    defStyleAttr: Int = 0
) : View(context, attrs, defStyleAttr) {

    private val density = resources.displayMetrics.density
    private val placeholderColor = ContextCompat.getColor(context, R.color.sb_raised)

    private val cardPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = ContextCompat.getColor(context, R.color.sb_surface)
    }

    private val borderPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = ContextCompat.getColor(context, R.color.sb_border)
        style = Paint.Style.STROKE
        strokeWidth = density
    }

    private val barPaint = Paint(Paint.ANTI_ALIAS_FLAG).apply {
        color = placeholderColor
    }

    private val shaderMatrix = Matrix()
    private var shimmer: LinearGradient? = null
    private var shimmerWidth = 0f
    private var phase = 0f
    private var animator: ValueAnimator? = null

    override fun onMeasure(widthMeasureSpec: Int, heightMeasureSpec: Int) {
        val desiredWidth = dp(320f).roundToInt()
        val desiredHeight = dp(416f).roundToInt()
        setMeasuredDimension(
            resolveSize(desiredWidth, widthMeasureSpec),
            resolveSize(desiredHeight, heightMeasureSpec)
        )
    }

    override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
        super.onSizeChanged(w, h, oldw, oldh)
        shimmer = null

        if (w > 0) {
            shimmerWidth = w * 0.65f
            shimmer = LinearGradient(
                0f,
                0f,
                shimmerWidth,
                0f,
                intArrayOf(
                    placeholderColor,
                    ContextCompat.getColor(context, R.color.sb_border),
                    placeholderColor
                ),
                floatArrayOf(0f, 0.5f, 1f),
                Shader.TileMode.CLAMP
            )
        }
    }

    override fun onAttachedToWindow() {
        super.onAttachedToWindow()
        if (isShown && windowVisibility == VISIBLE) {
            startShimmer()
        }
    }

    override fun onVisibilityAggregated(isVisible: Boolean) {
        super.onVisibilityAggregated(isVisible)
        if (isVisible && isAttachedToWindow && windowVisibility == VISIBLE) {
            startShimmer()
        } else {
            stopShimmer()
        }
    }

    override fun onDetachedFromWindow() {
        stopShimmer()
        super.onDetachedFromWindow()
    }

    private fun startShimmer() {
        if (animator != null) return

        // Keep the placeholders visible without animation if the user
        // has disabled system animations.
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O &&
            !ValueAnimator.areAnimatorsEnabled()
        ) {
            return
        }

        animator = ValueAnimator.ofFloat(0f, 1f).apply {
            duration = 1300L
            repeatCount = ValueAnimator.INFINITE
            interpolator = LinearInterpolator()
            addUpdateListener {
                phase = it.animatedValue as Float
                invalidate()
            }
        }
        animator?.start()
    }

    private fun stopShimmer() {
        val previous = animator
        animator = null
        previous?.removeAllUpdateListeners()
        previous?.cancel()
        phase = 0f
        invalidate()
    }

    override fun onDraw(canvas: Canvas) {
        super.onDraw(canvas)
        val w = width.toFloat()
        if (w < dp(96f)) return

        val gradient = shimmer
        if (gradient != null && animator != null) {
            shaderMatrix.setTranslate(
                -shimmerWidth + (w + shimmerWidth) * phase,
                0f
            )
            gradient.setLocalMatrix(shaderMatrix)
            barPaint.shader = gradient
        } else {
            barPaint.shader = null
            barPaint.color = placeholderColor
        }

        // Main summary placeholder.
        card(canvas, 0f, dp(0f), w, dp(102f))
        val heroInner = w - dp(40f)
        bar(canvas, dp(20f), dp(21f), heroInner * 0.52f, dp(13f))
        bar(canvas, dp(20f), dp(47f), heroInner * 0.76f, dp(29f))

        // Two small metric cards.
        val gap = dp(12f)
        val cell = (w - gap) / 2f
        metric(canvas, 0f, dp(114f), cell)
        metric(canvas, cell + gap, dp(114f), cell)

        // Neutral placeholders for the period breakdown.
        val chartY = dp(236f)
        card(canvas, 0f, chartY, w, dp(180f))
        val inner = w - dp(32f)
        bar(canvas, dp(16f), chartY + dp(18f), inner * 0.56f, dp(15f))

        repeat(3) { index ->
            val y = chartY + dp(52f + index * 39f)
            bar(canvas, dp(16f), y, inner * 0.29f, dp(9f))
            val amount = inner * 0.34f
            bar(canvas, w - dp(16f) - amount, y, amount, dp(9f))
            // Equal neutral tracks do not suggest actual sales values.
            bar(canvas, dp(16f), y + dp(15f), inner, dp(10f))
        }
    }

    private fun metric(canvas: Canvas, x: Float, y: Float, w: Float) {
        card(canvas, x, y, w, dp(110f))
        val inner = (w - dp(32f)).coerceAtLeast(dp(8f))
        val left = x + dp(16f)
        bar(canvas, left, y + dp(17f), inner * 0.76f, dp(12f))
        bar(canvas, left, y + dp(39f), inner * 0.62f, dp(25f))
        bar(canvas, left, y + dp(77f), inner * 0.47f, dp(10f))
    }

    private fun card(canvas: Canvas, x: Float, y: Float, w: Float, h: Float) {
        val radius = dp(22f)
        canvas.drawRoundRect(x, y, x + w, y + h, radius, radius, cardPaint)

        val inset = dp(0.5f)
        canvas.drawRoundRect(
            x + inset, y + inset, x + w - inset, y + h - inset,
            radius, radius, borderPaint
        )
    }

    private fun bar(canvas: Canvas, x: Float, y: Float, w: Float, h: Float) {
        if (w <= 0f) return
        val radius = minOf(dp(7f), h / 2f)
        canvas.drawRoundRect(x, y, x + w, y + h, radius, radius, barPaint)
    }

    private fun dp(value: Float): Float = value * density
}
